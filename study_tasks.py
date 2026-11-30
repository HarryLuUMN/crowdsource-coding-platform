"""Shared study task sets selected by a DSL URL path."""

IDYLL_CALCULATOR_ARTICLE = """# A Simple Shopping Calculator

Each item costs $5. Use this calculator to see how the total changes when you choose a different quantity.

## Choose Your Quantity

Choose how many items you would like to buy, from 0 to 10.

## Review Your Total

The selected quantity and total cost are shown below. Adjust the quantity to see both values update."""

IDYLL_CALCULATOR_DESCRIPTION = """Use the supplied article below to build an interactive calculator. Copy the article into the editor and add the interaction components; do not write new article prose.

Add a quantity slider ranging from 0 to 10. Each item costs $5. Display the selected quantity and the total cost, and update both values whenever the slider changes.

Place the slider in Choose Your Quantity and the quantity and total cost in Review Your Total. Use Run to test different quantities, inspect Compiled Article and Checks, and Submit when all requirements pass."""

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

IDYLL_EXPLORER_DESCRIPTION = """Build an interactive sales explorer using the supplied article below. Copy the article into the editor and add the interaction code; do not write new article prose. Use the fixed sales dataset with [data name:"sales" source:"sales-data.json" /]. It contains month, category, and sales for Books, Games, and Music.

Controls: add a Select bound to a category variable, with options All, Books, Games, Music (initially All), and a Range bound to a minimum-sales variable, min:0 max:500 step:10 (initially 0). Show both controls and keep them enabled.

Linked views: filter records by BOTH the selected category (All includes every category) and sales greater than or equal to the minimum. Pass the same filtered records to a Table and a point Chart with x:"month" y:"sales" color:"category". Both views must update whenever either control changes.

Summaries: use Display components with role:"count", role:"total", and role:"average" for matching-record count, sales total, and mean sales. Show the mean to two decimal places. With no matches, show count 0, total 0, average —, empty table/chart data, and exactly one visible message No matching records. Hide that message whenever matches exist.

Use the provided article headings to place controls, views, and summaries in the corresponding sections. Use Run to test multiple control combinations, inspect Compiled Article and Checks, and Submit when all requirements pass. Documentation explains the supplied components and supported array expressions."""

IDYLL_STORY_DESCRIPTION = """Complete the supplied starter below to build a scroll-driven sales story. Copy the whole starter into the editor. It already includes the full article, data loading, controls, Scroller/Pinned layout, and four Step sections. Do not write article prose or rebuild the layout.

Your work: complete only the five derived expressions chartRows, reference, highlighted, focus, and stageName. The starter compiles, but its initial expressions intentionally do not yet pass all Checks. Keep the supplied data, variables, helper expressions, and component structure.

Provided helpers: the starter loads the fixed sales-data.json dataset. selected contains the chosen category's records; monthlyAverage contains the mean sales across ALL categories for each month; aboveThreshold contains the selected category's records with sales strictly greater than threshold. These are already calculated for you. The category control starts at Books; the threshold control ranges from 0 to 500 with step 10 and starts at 150.

Stage 0 (Overview): show all sales records, with no category focus, reference line, or highlights. Stage 1 (Focus): show all records and focus the selected category. Stage 2 (Average): show only selected records and use monthlyAverage as the reference line. Stage 3 (Threshold): show only selected records and use aboveThreshold as the highlights, with no reference line. Use empty arrays for inactive reference/highlight layers, and an empty string when no category is focused.

Make stageName show Overview, Focus, Average, or Threshold for stage 0, 1, 2, or 3. The existing Scroller updates stage automatically in both scroll directions. Changing a control must immediately update the current chart without resetting the stage or the other control.

Use Run, inspect Compiled Article, and scroll forward and backward through all four sections. Try different categories and thresholds, use the separate stage Checks to find remaining errors, then Submit when all requirements pass."""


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
