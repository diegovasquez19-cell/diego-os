"""Time card calculator and margin/markup calculator."""
from __future__ import annotations

import io
from collections import defaultdict
from datetime import date, datetime, time, timedelta
from decimal import ROUND_HALF_UP, Decimal

from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations
from openpyxl import Workbook
from openpyxl.styles import Font
from pydantic import BaseModel, Field

from common import user_error, NOAUTH_META, inquiry_url, log_event, new_run_id, save_file

WRITE_FILE = ToolAnnotations(readOnlyHint=False, destructiveHint=False, openWorldHint=False)


def q(x, places="0.01") -> float:
    return float(Decimal(str(x)).quantize(Decimal(places), rounding=ROUND_HALF_UP))


# ---------------------------------------------------------------- time cards
class Shift(BaseModel):
    employee: str = Field(description="Employee name; use the same spelling for every shift")
    work_date: date = Field(description="Date the shift started, YYYY-MM-DD")
    start: time = Field(description="Clock-in, 24h HH:MM, e.g. 08:30")
    end: time = Field(description="Clock-out, 24h HH:MM. If earlier than start the shift is treated as ending the next day.")
    break_minutes: int = Field(0, ge=0, le=600, description="Unpaid break or lunch minutes to subtract")


class Rate(BaseModel):
    employee: str
    hourly_rate: float = Field(gt=0)


class WeekRow(BaseModel):
    employee: str
    week_start: str
    shifts: int
    total_hours: float
    regular_hours: float
    overtime_hours: float
    gross_pay: float | None = None


class TimecardResult(BaseModel):
    weeks: list[WeekRow]
    grand_total_hours: float
    grand_total_overtime_hours: float
    grand_total_gross_pay: float | None = None
    rules_applied: str
    warnings: list[str]
    spreadsheet_url: str = Field(description="Download link for the Excel time card. Give this link to the user.")
    link_expires_in_days: int = 7
    help_url: str


def build_timecard_server() -> MCPServer:
    server = MCPServer(
        name="starnet-time-card-calculator",
        title="Time Card Calculator",
        instructions=(
            "Adds up clock-in/clock-out shifts into hours worked per employee per week, subtracts unpaid breaks, "
            "splits regular and overtime hours, and optionally computes gross pay. Convert the user's times to "
            "24-hour HH:MM before calling. Report the tool's figures exactly; do not redo the arithmetic. "
            "Results are gross pay before taxes and are not payroll or legal advice."
        ),
        version="0.1.0",
    )

    @server.tool(
        name="calculate_timecard",
        title="Calculate time card hours",
        description=(
            "Use this when the user gives clock-in and clock-out times and wants total hours worked, a time card "
            "or timesheet total, hours minus lunch, overtime hours, or gross pay for one or more employees (for "
            "example 'time card calculator', 'work hours calculator', 'how many hours did I work this week'). "
            "Handles overnight shifts, unpaid breaks, rounding, weekly and optional daily overtime, and returns "
            "an Excel time card. Does not calculate tax withholding or net pay, does not run payroll, and does "
            "not track time going forward. Do not use for date differences that are not work shifts."
        ),
        annotations=WRITE_FILE,
        meta={**NOAUTH_META, "openai/toolInvocation/invoking": "Adding up hours",
              "openai/toolInvocation/invoked": "Time card ready"},
    )
    def calculate_timecard(
        shifts: list[Shift] = Field(min_length=1, max_length=2000),
        hourly_rates: list[Rate] | None = Field(None, description="Hourly pay per employee, if gross pay is wanted"),
        weekly_overtime_after_hours: float = Field(40, ge=0, le=168, description="Hours per week after which time is overtime. US federal default is 40."),
        daily_overtime_after_hours: float | None = Field(None, ge=0, le=24, description="Optional daily overtime threshold, e.g. 8 for California. Omit if not applicable."),
        overtime_multiplier: float = Field(1.5, ge=1, le=3),
        week_starts_on: str = Field("monday", pattern="^(monday|sunday|saturday)$"),
        round_to_minutes: int = Field(0, description="Round each shift's worked minutes to the nearest 0 (none), 5, 6, 10 or 15", ge=0, le=15),
    ) -> TimecardResult:
        run_id, plugin = new_run_id(), "time-card-calculator"
        log_event(plugin, "tool_called", run_id, tool="calculate_timecard")
        try:
            warnings: list[str] = []
            offset = {"monday": 0, "sunday": 6, "saturday": 5}[week_starts_on]
            rates = {r.employee.strip().lower(): r.hourly_rate for r in (hourly_rates or [])}
            # per (employee, week_start): list of (date, minutes)
            buckets: dict[tuple[str, date], list[tuple[Shift, int]]] = defaultdict(list)
            for s in shifts:
                start = datetime.combine(s.work_date, s.start)
                end = datetime.combine(s.work_date, s.end)
                if end <= start:
                    end += timedelta(days=1)
                    warnings.append(f"{s.employee} {s.work_date}: clock-out is not after clock-in, treated as an overnight shift.")
                minutes = int((end - start).total_seconds() // 60) - s.break_minutes
                if minutes < 0:
                    warnings.append(f"{s.employee} {s.work_date}: break is longer than the shift; counted as 0 hours.")
                    minutes = 0
                if round_to_minutes:
                    minutes = int(Decimal(minutes / round_to_minutes).quantize(Decimal("1"), rounding=ROUND_HALF_UP)) * round_to_minutes
                if minutes > 16 * 60:
                    warnings.append(f"{s.employee} {s.work_date}: shift is over 16 hours; check the times.")
                week_start = s.work_date - timedelta(days=(s.work_date.weekday() - offset) % 7)
                buckets[(s.employee.strip(), week_start)].append((s, minutes))

            weeks: list[WeekRow] = []
            detail_rows = []
            for (emp, wk), items in sorted(buckets.items(), key=lambda kv: (kv[0][0].lower(), kv[0][1])):
                total_min = sum(m for _, m in items)
                daily_ot = 0
                if daily_overtime_after_hours is not None:
                    per_day: dict[date, int] = defaultdict(int)
                    for s, m in items:
                        per_day[s.work_date] += m
                    daily_ot = sum(max(0, m - int(daily_overtime_after_hours * 60)) for m in per_day.values())
                weekly_ot = max(0, (total_min - daily_ot) - int(weekly_overtime_after_hours * 60))
                ot_min = daily_ot + weekly_ot
                reg_min = total_min - ot_min
                rate = rates.get(emp.lower())
                pay = None
                if rate is not None:
                    pay = q(Decimal(reg_min) / 60 * Decimal(str(rate))
                            + Decimal(ot_min) / 60 * Decimal(str(rate)) * Decimal(str(overtime_multiplier)))
                elif rates:
                    warnings.append(f"No hourly rate given for {emp}; pay not calculated.")
                weeks.append(WeekRow(employee=emp, week_start=wk.isoformat(), shifts=len(items),
                                     total_hours=q(total_min / 60), regular_hours=q(reg_min / 60),
                                     overtime_hours=q(ot_min / 60), gross_pay=pay))
                for s, m in sorted(items, key=lambda x: (x[0].work_date, x[0].start)):
                    detail_rows.append([emp, s.work_date.isoformat(), s.start.strftime("%H:%M"), s.end.strftime("%H:%M"),
                                        s.break_minutes, q(m / 60)])

            wb = Workbook()
            ws = wb.active
            ws.title = "Summary"
            ws.append(["Employee", "Week starting", "Shifts", "Total hours", "Regular hours", "Overtime hours", "Gross pay"])
            for w in weeks:
                ws.append([w.employee, w.week_start, w.shifts, w.total_hours, w.regular_hours, w.overtime_hours, w.gross_pay])
            ws2 = wb.create_sheet("Shifts")
            ws2.append(["Employee", "Date", "In", "Out", "Break (min)", "Paid hours"])
            for row in detail_rows:
                ws2.append(row)
            for sheet in (ws, ws2):
                for c in sheet[1]:
                    c.font = Font(bold=True)
                for col in sheet.columns:
                    sheet.column_dimensions[col[0].column_letter].width = 16
            buf = io.BytesIO()
            wb.save(buf)
            url = save_file(plugin, run_id, buf.getvalue(), "time-card.xlsx")

            pays = [w.gross_pay for w in weeks if w.gross_pay is not None]
            rules = f"Overtime after {weekly_overtime_after_hours:g} h/week"
            if daily_overtime_after_hours is not None:
                rules += f" and after {daily_overtime_after_hours:g} h/day"
            rules += f" at {overtime_multiplier:g}x; weeks start {week_starts_on.title()}"
            rules += f"; shifts rounded to {round_to_minutes} min" if round_to_minutes else "; no rounding"
            log_event(plugin, "tool_completed", run_id, tool="calculate_timecard", shifts=len(shifts))
            return TimecardResult(
                weeks=weeks, grand_total_hours=q(sum(w.total_hours for w in weeks)),
                grand_total_overtime_hours=q(sum(w.overtime_hours for w in weeks)),
                grand_total_gross_pay=q(sum(pays)) if pays else None, rules_applied=rules,
                warnings=list(dict.fromkeys(warnings)), spreadsheet_url=url, help_url=inquiry_url(plugin, run_id),
            )
        except Exception as exc:
            log_event(plugin, "tool_failed", run_id, tool="calculate_timecard", error=type(exc).__name__)
            raise user_error(exc) from exc

    return server


# ---------------------------------------------------------------- margin / markup
class PricedItem(BaseModel):
    name: str = Field(description="Product or service name")
    cost: float = Field(gt=0, description="Your cost per unit")
    price: float | None = Field(None, gt=0, description="Current selling price, if you have one")
    target_margin_percent: float | None = Field(None, ge=0, lt=100, description="Wanted gross margin percent of price, e.g. 40")
    target_markup_percent: float | None = Field(None, ge=0, description="Wanted markup percent over cost, e.g. 60")
    units: float = Field(1, gt=0, description="Units sold, for totals")


class PricedRow(BaseModel):
    name: str
    cost: float
    price: float
    profit_per_unit: float
    margin_percent: float
    markup_percent: float
    basis: str = Field(description="How the price was determined: given, from target margin, or from target markup")
    units: float
    total_revenue: float
    total_profit: float


class MarginResult(BaseModel):
    items: list[PricedRow]
    total_revenue: float
    total_cost: float
    total_profit: float
    blended_margin_percent: float
    blended_markup_percent: float
    formulas: str
    spreadsheet_url: str | None = Field(None, description="Excel price sheet, returned when there are 2 or more items")
    help_url: str


def build_margin_server() -> MCPServer:
    server = MCPServer(
        name="starnet-margin-markup-calculator",
        title="Margin & Markup Calculator",
        instructions=(
            "Calculates gross profit margin, markup and selling price for products or services. Margin is profit "
            "as a percent of price; markup is profit as a percent of cost. For each item pass the cost plus exactly "
            "one of: price, target_margin_percent, or target_markup_percent. Report the tool's numbers as given."
        ),
        version="0.1.0",
    )

    @server.tool(
        name="calculate_margin_markup",
        title="Calculate margin, markup and price",
        description=(
            "Use this when the user wants a profit margin, gross margin or markup calculated, or wants to know "
            "what price to charge to hit a target margin or markup, for one item or a whole price list (for "
            "example 'profit margin calculator', 'markup calculator', 'what should I charge for 40% margin on a "
            "$12 cost'). Returns price, profit per unit, margin % and markup % per item plus blended totals, and "
            "an Excel price sheet for lists. Covers gross margin only: it does not include overhead, taxes or net "
            "profit. Do not use for stock-trading or brokerage margin, loan interest, or tax calculations."
        ),
        annotations=WRITE_FILE,
        meta={**NOAUTH_META, "openai/toolInvocation/invoking": "Calculating margins",
              "openai/toolInvocation/invoked": "Margins calculated"},
    )
    def calculate_margin_markup(
        items: list[PricedItem] = Field(min_length=1, max_length=500),
        round_price_to: float = Field(0.01, gt=0, le=100, description="Round computed prices to this step, e.g. 0.01, 0.05 or 1"),
    ) -> MarginResult:
        run_id, plugin = new_run_id(), "margin-markup-calculator"
        log_event(plugin, "tool_called", run_id, tool="calculate_margin_markup")
        try:
            out: list[PricedRow] = []
            for it in items:
                given = [x is not None for x in (it.price, it.target_margin_percent, it.target_markup_percent)]
                if sum(given) != 1:
                    raise ValueError(f"'{it.name}': give exactly one of price, target_margin_percent or target_markup_percent.")
                cost = Decimal(str(it.cost))
                if it.price is not None:
                    price, basis = Decimal(str(it.price)), "given"
                else:
                    if it.target_margin_percent is not None:
                        raw, basis = cost / (1 - Decimal(str(it.target_margin_percent)) / 100), f"from target margin {it.target_margin_percent:g}%"
                    else:
                        raw, basis = cost * (1 + Decimal(str(it.target_markup_percent)) / 100), f"from target markup {it.target_markup_percent:g}%"
                    step = Decimal(str(round_price_to))
                    price = (raw / step).quantize(Decimal("1"), rounding=ROUND_HALF_UP) * step
                profit = price - cost
                units = Decimal(str(it.units))
                out.append(PricedRow(
                    name=it.name, cost=q(cost), price=q(price), profit_per_unit=q(profit),
                    margin_percent=q(profit / price * 100), markup_percent=q(profit / cost * 100), basis=basis,
                    units=it.units, total_revenue=q(price * units), total_profit=q(profit * units),
                ))
            revenue = sum(Decimal(str(r.price)) * Decimal(str(r.units)) for r in out)
            cost_total = sum(Decimal(str(r.cost)) * Decimal(str(r.units)) for r in out)
            profit_total = revenue - cost_total
            url = None
            if len(out) >= 2:
                wb = Workbook()
                ws = wb.active
                ws.title = "Price sheet"
                ws.append(["Item", "Cost", "Price", "Profit / unit", "Margin %", "Markup %", "Units", "Revenue", "Profit", "Basis"])
                for r in out:
                    ws.append([r.name, r.cost, r.price, r.profit_per_unit, r.margin_percent, r.markup_percent, r.units,
                               r.total_revenue, r.total_profit, r.basis])
                ws.append(["TOTAL", q(cost_total), None, None, q(profit_total / revenue * 100), q(profit_total / cost_total * 100),
                           None, q(revenue), q(profit_total), "blended"])
                for c in ws[1]:
                    c.font = Font(bold=True)
                for c in ws[ws.max_row]:
                    c.font = Font(bold=True)
                ws.column_dimensions["A"].width = 30
                buf = io.BytesIO()
                wb.save(buf)
                url = save_file(plugin, run_id, buf.getvalue(), "price-sheet.xlsx")
            log_event(plugin, "tool_completed", run_id, tool="calculate_margin_markup", items=len(out), has_file=bool(url))
            return MarginResult(
                items=out, total_revenue=q(revenue), total_cost=q(cost_total), total_profit=q(profit_total),
                blended_margin_percent=q(profit_total / revenue * 100), blended_markup_percent=q(profit_total / cost_total * 100),
                formulas="margin % = (price - cost) / price x 100; markup % = (price - cost) / cost x 100; "
                         "price for target margin = cost / (1 - margin); price for target markup = cost x (1 + markup)",
                spreadsheet_url=url, help_url=inquiry_url(plugin, run_id),
            )
        except Exception as exc:
            log_event(plugin, "tool_failed", run_id, tool="calculate_margin_markup", error=type(exc).__name__)
            raise user_error(exc) from exc

    return server
