from kernelCI_app.helpers.errorHandling import NOT_FOUND_SINCE, version_number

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


def versioned_contract(result, generator, request, public):
    version = getattr(generator, "api_version", None)
    if request is not None and getattr(request, "version", None):
        version = request.version

    number = version_number(version)
    not_found_paths = (
        _not_found_paths(generator)
        if number is not None and number >= NOT_FOUND_SINCE
        else set()
    )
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

    success_schema = {
        "#/components/schemas/TreeLatestResponseOrError": (
            "#/components/schemas/TreeLatestResponse"
        ),
        "#/components/schemas/SummaryResponseOrError": (
            "#/components/schemas/SummaryResponse"
        ),
        "#/components/schemas/TreeDetailsFullResponseOrError": (
            "#/components/schemas/TreeDetailsFullResponse"
        ),
    }

    for path, path_item in result.get("paths", {}).items():
        if not isinstance(path_item, dict):
            continue
        for method, operation in path_item.items():
            if not isinstance(operation, dict) or method.startswith("x-"):
                continue
            if number is not None and number < NOT_FOUND_SINCE:
                operation["deprecated"] = True
            elif path in not_found_paths:
                operation.setdefault("responses", {})["404"] = missing
            if number is not None and number >= NOT_FOUND_SINCE:
                _use_success_schema(operation, success_schema)
    return result


def _use_success_schema(operation, success_schema):
    schema = (
        operation.get("responses", {})
        .get("200", {})
        .get("content", {})
        .get("application/json", {})
        .get("schema", {})
    )
    ref = schema.get("$ref")
    if ref in success_schema:
        schema["$ref"] = success_schema[ref]
