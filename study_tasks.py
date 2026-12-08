"""Shared study task sets selected by a DSL URL path."""

IDYLL_CALCULATOR_ARTICLE = """# A Simple Shopping Calculator

Each item costs $5. Use this calculator to see how the total changes when you choose a different quantity.

## Choose Your Quantity

Choose how many items you would like to buy, from 0 to 10.

## Review Your Total

The selected quantity and total cost are shown below. Adjust the quantity to see both values update."""

IDYLL_CALCULATOR_DESCRIPTION = """Copy the supplied article. You do not need to write new prose.

## Add the calculator

- Under Choose Your Quantity, add a slider from 0 to 10, with step 1.
- Under Review Your Total, display the quantity and total cost at $5 per item.
- Update both values whenever the slider changes.

Run to test. Submit when all Checks pass."""

IDYLL_EXPLORER_ARTICLE = """# Exploring Sales Across Categories

Monthly sales can vary considerably across product categories. A useful comparison starts by choosing which records to examine.

## Choose Your View

Select a product category and a minimum sales value. A record should appear only when it matches both selections.

## Inspect the Records

The table shows the records included in the current selection. The chart presents those same records over time, making individual observations easier to compare.

## Summarize the Selection

The number of matching records, total sales, and average sales describe the current selection. These summaries should change whenever either control changes.

## When Nothing Matches

Some combinations of category and minimum sales may produce no matching records. In that case, the article should clearly explain that there are no results."""

IDYLL_STORY_ARTICLE = """# A Closer Look at Monthly Sales

A single chart can answer different questions depending on what we choose to emphasize. Scroll through this article to examine the same sales data from four perspectives.

[data name:"sales" source:"sales-data.json" /]
[var name:"category" value:"Books" /]
[var name:"threshold" value:150 /]
[var name:"stage" value:0 /]
[derived name:"selected" value:`sales.filter(row => row.category === category)` /]
[derived name:"monthlyAverage" value:`sales.filter(row => row.category === "Books").map(row => ({month:row.month, sales:sales.filter(item => item.month === row.month).reduce((sum,item) => sum + item.sales,0) / sales.filter(item => item.month === row.month).length}))` /]
[derived name:"aboveThreshold" value:`selected.filter(row => row.sales > threshold)` /]

[derived name:"chartRows" value:sales /]
[derived name:"reference" value:`[]` /]
[derived name:"highlighted" value:`[]` /]
[derived name:"focus" value:"" /]
[derived name:"stageName" value:"Overview" /]

[Scroller step:stage]
[Step index:0]
## 1. See the Whole Picture

Begin with the monthly sales trends for all product categories. Comparing the lines reveals how the categories change over the same period.
[/Step]
[Step index:1]
## 2. Focus on One Category

Choose a category to examine more closely. Emphasize its sales trend while keeping the other categories visible as context.
[/Step]
[Step index:2]
## 3. Compare with the Monthly Average

Compare the selected category with the average sales across all categories in each month. The average provides a reference for identifying months when the selected category performs above or below the broader pattern.
[/Step]
[Step index:3]
## 4. Find Months Above a Threshold

Choose a sales threshold and identify the selected category's months that exceed it. Changing the category or threshold should immediately update the highlighted observations.
[/Step]
[Pinned]
Category: [Select value:category options:`["Books", "Games", "Music"]` /]
Sales threshold: [Range value:threshold min:0 max:500 step:10 /]
Current stage: [Display role:"stage" value:stageName /]
[Chart data:chartRows type:"line" x:"month" y:"sales" color:"category" focus:focus reference:reference highlight:highlighted /]
[/Pinned]
[/Scroller]

## Revisit the Story

Scroll back to an earlier section to revisit that perspective. Your category and threshold selections should remain available throughout the article."""

IDYLL_EXPLORER_DESCRIPTION = """Copy the supplied article. Load [data name:"sales" source:"sales-data.json" /].

## Controls

Bind two enabled controls to separate variables:

- Category: `Select` with All, Books, Games, Music. Start at All.
- Minimum sales: `Range` from 0 to 500, step 10. Start at 0.

## Linked views

- Keep records matching the category (All includes every category) and `sales >= minimum`.
- Show the same records in one `Table` and one point `Chart`: `x:"month"`, `y:"sales"`, `color:"category"`.
- Update both views when either control changes.

## Summary

- Use `Display` roles `"count"`, `"total"`, and `"average"` for record count, total sales, and mean sales (two decimals).
- With no matches: show 0, 0, and —; clear both views; show `No matching records.` exactly once.
- Hide that message when records match.

Run to test. Submit when all Checks pass."""

IDYLL_STORY_DESCRIPTION = """Copy the supplied starter. Its `sales-data.json` loading, layout, controls, and helpers are ready to use.

## Complete five expressions

Edit only `chartRows`, `focus`, `reference`, `highlighted`, and `stageName`. Keep the supplied structure.

## Stage behavior

- 0 — Overview: show all sales, with no focus, reference, or highlights.
- 1 — Focus: show all sales and focus the selected category.
- 2 — Average: show `selected` records with `monthlyAverage` as the all-category mean reference line.
- 3 — Threshold: show `selected` records and highlight `aboveThreshold` (`sales > threshold`).

## Keep the interactions working

- Use the supplied helpers. Set inactive reference/highlight layers to `[]` and unused focus to `""`.
- Show the corresponding stage name.
- Update the current view when controls change, without resetting the stage or other selection.

Run to test both scroll directions. Submit when all Checks pass."""


DSL_TASK_CATALOG = {
    "knitscript": {
        "label": "KnitScript",
        "tasks": [
            {"id": "knitscript-plain-v1", "label": "Task 01 — Plain swatch", "description": "Write a KnitScript program from scratch that produces a 10-stitch-wide rectangular stockinette swatch with six complete fabric rows. Use a ten-needle alternating-tuck cast-on followed by two securing knit rows, release the hook, then knit six fabric rows. Finish by taking the carrier out."},
            {"id": "knitscript-ribbed-v1", "label": "Task 02 — Ribbed swatch", "description": "Write a KnitScript program from scratch that produces a 10-stitch-wide, six-row ribbed swatch. Alternate front- and back-bed stitches across the width. Begin with a ten-needle front-bed alternating-tuck cast-on and two securing rows before releasing the hook; transfer alternating stitches to the back bed for the six fabric rows and finish by taking the carrier out."},
            {"id": "knitscript-striped-v1", "label": "Task 03 — Striped swatch", "description": "Write a KnitScript program from scratch that produces a 10-stitch-wide stockinette swatch with two horizontal color sections. Use one yarn carrier for three fabric rows and a second carrier for the following three rows, Begin with a ten-needle alternating-tuck cast-on and two securing rows before releasing the hook. Take each carrier out after its section; the second carrier must be released correctly."},
        ],
    },
    "vega-lite": {
        "label": "Vega-Lite",
        "tasks": [
            {"id": "vega-lite-bar-v1", "label": "Task 01 — Bar chart", "description": "Create a Vega-Lite program from scratch showing total sales by category as a bar chart. Use /sales-data.json, whose fields are month, category and sales. Sum sales within each category and include a chart title and axis titles."},
            {"id": "vega-lite-line-v1", "label": "Task 02 — Line chart", "description": "Create a Vega-Lite program from scratch showing sales over time as a line chart. Use /sales-data.json, whose fields are month, category and sales. Show separate colored lines for Books and Games, exclude Music, and include a chart title and axis titles."},
            {"id": "vega-lite-scatter-v1", "label": "Task 03 — Scatterplot", "description": "Create a Vega-Lite program from scratch showing a scatterplot of month number versus sales. Use /sales-data.json, whose fields are month, category and sales. Derive month number from month, use color to distinguish categories, exclude records with sales below 120, and include a chart title and axis titles."},
        ],
    },
    "idyll": {
        "label": "Idyll",
        "tasks": [
            {"id": "idyll-calculator-v1", "label": "Task 01 — Interactive calculator", "description": IDYLL_CALCULATOR_DESCRIPTION, "article": IDYLL_CALCULATOR_ARTICLE},
            {"id": "idyll-explorer-v2", "label": "Task 02 — Linked sales explorer", "description": IDYLL_EXPLORER_DESCRIPTION, "article": IDYLL_EXPLORER_ARTICLE},
            {"id": "idyll-story-v2", "label": "Task 03 — Scroll-driven sales story", "description": IDYLL_STORY_DESCRIPTION, "article": IDYLL_STORY_ARTICLE},
        ],
    },
    "penrose": {
        "label": "Penrose",
        "tasks": [
            {"id": "penrose-nested-v1", "label": "Task 01 — Nested sets", "description": "Write a Penrose Substance program from scratch declaring sets A, B and C. Specify that A is a subset of B and B is a subset of C. Label all sets. The Domain and Style are supplied."},
            {"id": "penrose-overlap-v1", "label": "Task 02 — Overlapping sets", "description": "Write a Penrose Substance program from scratch declaring sets A, B and C. Specify that A and B intersect, while C is disjoint from both A and B. Label all sets. The Domain and Style are supplied."},
            {"id": "penrose-points-v1", "label": "Task 03 — Points and sets", "description": "Write a Penrose Substance program from scratch declaring disjoint sets A and B and points p and q. Place p inside A and outside B; place q inside B and outside A. Label all objects. The Domain and Style are supplied."},
        ],
    },
}

TASK_DSL = {task["id"]: dsl for dsl, entry in DSL_TASK_CATALOG.items() for task in entry["tasks"]}
LEGACY_TASK_DSL = {
    "stockinette-swatch-v1": "knitscript",
    "vega-lite-sales-v1": "vega-lite",
    "idyll-playground-v1": "idyll",
    "penrose-playground-v1": "penrose",
}


def validate_task_dsl(task_id, dsl):
    if not isinstance(task_id, str):
        raise ValueError("task_id must be a string")
    expected = TASK_DSL.get(task_id) or LEGACY_TASK_DSL.get(task_id)
    if task_id in TASK_DSL and dsl is None:
        raise ValueError("dsl is required for this task")
    if dsl is not None and (not isinstance(dsl, str) or dsl not in DSL_TASK_CATALOG or dsl != expected):
        raise ValueError("Task does not belong to the selected DSL")
