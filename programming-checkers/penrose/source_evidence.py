"""Read the original Substance rules and the statements Penrose generated from them."""


def read_objects(objects):
    """Keep each declared name and its type, for example p_0 and Point."""
    names = {}
    for name, declaration in objects.items():
        names[name] = declaration["name"]["value"]
    return names


def read_predicates(statements):
    """List the relationships in the order Penrose expanded them."""
    relationships = []
    for statement in statements:
        if statement["tag"] != "ApplyPredicate":
            continue
        arguments = []
        for argument in statement["args"]:
            arguments.append(argument["value"])
        relationships.append({"name": statement["name"]["value"], "args": arguments})
    return relationships


def read_indexed_rules(original, expanded):
    """Match each indexed rule to the names and relationships it actually produced."""
    # Expanded statements keep the line and column of their original instruction.
    by_position = {}
    for statement in expanded:
        start = statement["start"]
        position = (start["line"], start["col"])
        if position not in by_position:
            by_position[position] = []
        by_position[position].append(statement)

    rules = []
    for instruction in original:
        if instruction["tag"] != "StmtSet":
            continue

        body = instruction["stmt"]
        start = body["start"]
        position = (start["line"], start["col"])
        # An empty range or a condition that never matches produces no statements.
        generated = by_position.get(position, [])
        names = []
        for statement in generated:
            if statement["tag"] == "Decl":
                names.append(statement["name"]["value"])

        rule = {
            "type": body["tag"],
            "names": names,
            "predicates": read_predicates(generated),
            "hasWhere": instruction["iset"].get("condition") is not None,
        }
        if "type" in body:
            rule["objectType"] = body["type"]["name"]["value"]
        rules.append(rule)
    return rules
