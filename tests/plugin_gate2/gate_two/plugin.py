"""A second stand-in verifier (tests/test_hosted.py): with two installed, hosted mode refuses every request."""


def verify(request):
    return {"name": "Someone else"}
