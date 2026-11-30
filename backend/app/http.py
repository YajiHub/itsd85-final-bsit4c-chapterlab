from fastapi import Response


def located(response: Response, path: str) -> None:
    """Set the Location header of a 201 response to the created resource."""
    response.headers["Location"] = f"/api/v1{path}"
