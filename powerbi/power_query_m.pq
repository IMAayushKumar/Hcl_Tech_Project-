// ============================================================================
// power_query_m.pq
// Power Query M Scripts for Loading Cleaned CSVs & Generating DimDate
// Replace <PROJECT_ROOT> with your local repo path before refreshing in Power BI.
// ============================================================================

// 1. Parameter: ProjectRootPath
// "<PROJECT_ROOT>\\data\\processed\\"

// 2. mart_inventory_rop
let
    Source = Csv.Document(File.Contents(ProjectRootPath & "mart_inventory_rop.csv"), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.None]),
    PromotedHeaders = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    Typed = Table.TransformColumnTypes(PromotedHeaders, {
        {"snapshot_date", type date},
        {"product_id", type text},
        {"warehouse_id", type text},
        {"on_hand_qty", Int64.Type},
        {"reserved_qty", Int64.Type},
        {"in_transit_qty", Int64.Type},
        {"available_qty", Int64.Type},
        {"unit_cost", type number},
        {"unit_price", type number},
        {"total_units_sold", Int64.Type},
        {"annual_net_revenue", type number},
        {"avg_daily_demand", type number},
        {"std_daily_demand", type number},
        {"effective_lead_time_days", type number},
        {"safety_stock", Int64.Type},
        {"reorder_point", Int64.Type},
        {"eoq", Int64.Type},
        {"stock_cover_days", type number},
        {"is_zero_sales", Int64.Type},
        {"is_stock_out", Int64.Type},
        {"is_below_rop", Int64.Type},
        {"inventory_value", type number},
        {"suggested_order_qty", Int64.Type},
        {"daily_revenue_at_risk", type number}
    })
in
    Typed

// 3. fact_daily_sales
let
    Source = Csv.Document(File.Contents(ProjectRootPath & "fact_daily_sales.csv"), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.None]),
    PromotedHeaders = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    Typed = Table.TransformColumnTypes(PromotedHeaders, {
        {"sale_id", type text},
        {"sale_date", type date},
        {"product_id", type text},
        {"warehouse_id", type text},
        {"units_sold", Int64.Type},
        {"unit_price", type number},
        {"discount_pct", type number},
        {"gross_revenue", type number},
        {"net_revenue", type number}
    })
in
    Typed

// 4. DimDate (2025 Calendar Table)
let
    StartDate = #date(2025, 1, 1),
    EndDate = #date(2025, 12, 31),
    DayCount = Duration.Days(EndDate - StartDate) + 1,
    DateList = List.Dates(StartDate, DayCount, #duration(1, 0, 0, 0)),
    TableFromList = Table.FromList(DateList, Splitter.SplitByNothing(), {"Date"}),
    TypedDate = Table.TransformColumnTypes(TableFromList, {{"Date", type date}}),
    AddYear = Table.AddColumn(TypedDate, "Year", each Date.Year([Date]), Int64.Type),
    AddQuarter = Table.AddColumn(AddYear, "Quarter", each "Q" & Number.ToText(Date.QuarterOfYear([Date])), type text),
    AddMonthNum = Table.AddColumn(AddQuarter, "MonthNum", each Date.Month([Date]), Int64.Type),
    AddMonthName = Table.AddColumn(AddMonthNum, "MonthName", each Date.ToText([Date], "MMM"), type text),
    AddYearMonth = Table.AddColumn(AddMonthName, "YearMonth", each Date.ToText([Date], "yyyy-MM"), type text)
in
    AddYearMonth
