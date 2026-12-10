_MISSING = {
    "type": "object",
    "properties": {
        "error": {"type": "string"},
        "resource": {"type": "string"},
        "hash": {"type": "string"},
    },
    "required": ["error", "resource"],
}


def _view_cls(callback):
    # csrf_exempt wraps dispatch, and that inner function has no view class.
    seen = set()
    fn = callback
    while fn is not None and id(fn) not in seen:
        seen.add(id(fn))
        view_cls = getattr(fn, "cls", None)
        if view_cls is not None:
            return view_cls
        fn = getattr(fn, "__wrapped__", None)
    return None


def _not_found_paths(generator) -> set[str]:
    paths = set()
    for path, _, _, callback in getattr(generator, "endpoints", ()) or ():
        view_cls = _view_cls(callback)
        if view_cls is None or not getattr(view_cls, "has_missing_resource", False):
            continue
        if not path.startswith("/"):
            path = "/" + path
        paths.add(path)
    return paths


def missing_resource_contract(result, generator, request, public):
    not_found_paths = _not_found_paths(generator)
    missing = None
    if not_found_paths:
        schemas = result.setdefault("components", {}).setdefault("schemas", {})
        schemas.setdefault("MissingResource", _MISSING)
        missing = {
            "description": "The requested resource does not exist.",
            "content": {
                "application/json": {
                    "schema": {"$ref": "#/components/schemas/MissingResource"}
                }
            },
        }

    for path, path_item in result.get("paths", {}).items():
        if not isinstance(path_item, dict):
            continue
        for method, operation in path_item.items():
            if not isinstance(operation, dict) or method.startswith("x-"):
                continue
            if path in not_found_paths:
                operation.setdefault("responses", {})["404"] = missing
    return result
