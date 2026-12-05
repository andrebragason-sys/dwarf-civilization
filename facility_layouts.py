"""Fixed candidate furniture and zone tasks for the excavated starter shelter."""


def starter_layout(plan: dict) -> list[dict]:
    """Return a compact, deterministic furnishing plan for one starter excavation.

    Task coordinates are on the excavated level (one z below the supplied plan).
    ``source`` retains the original survey coordinate so downstream receipts can
    distinguish the plan anchor from the furniture/zone coordinate.
    """
    if not isinstance(plan, dict):
        raise ValueError("plan must be a dictionary")
    if any(type(plan.get(k)) is not int or not 0 <= plan[k] < 10000
           for k in ("x", "y", "z")):
        raise ValueError("plan coordinates must be bounded nonnegative integers")
    if "include_chest" in plan and type(plan["include_chest"]) is not bool:
        raise ValueError("include_chest must be a boolean")

    x, y, surface_z = (plan[k] for k in ("x", "y", "z"))
    z = surface_z - 1
    # The layout uses the room's western edge at x-1 and its southern edge at y+11.
    if x < 1 or surface_z < 1 or x + 3 >= 10000 or y + 11 >= 10000:
        raise ValueError("starter layout would exceed bounded map coordinates")

    source = {"x": x, "y": y, "z": surface_z}
    tasks = []

    def add(action, kind, tx, ty, width=1, height=1):
        task_id = f"starter-{len(tasks) + 1:02d}"
        tasks.append({
            "id": task_id,
            "action": action,
            "kind": kind,
            "x": tx,
            "y": ty,
            "z": z,
            "width": width,
            "height": height,
            "source": dict(source),
        })

    # Two beds along each side of the dormitory, four rows deep.
    for row in range(4):
        add("place_furniture", "bed", x - 1, y + 7 + row)
        add("place_furniture", "bed", x + 3, y + 7 + row)

    # Furniture occupies the southern room row, adjacent to the dining zone.
    add("place_furniture", "table", x, y + 11)
    add("place_furniture", "chair", x + 1, y + 11)
    if plan.get("include_chest", False):
        add("place_furniture", "chest", x + 3, y + 11)

    add("create_zone", "dormitory", x - 1, y + 7, width=5, height=4)
    add("create_zone", "dining", x, y + 11, width=3, height=1)

    # This temporary food pile overlaps the central corridor; ordinary items
    # remain walkable, and the corridor is intentionally kept furniture-free.
    add("create_stockpile", "food", x, y + 4, width=3, height=2)
    return tasks
