def pytest_collection_modifyitems(items):
    """Write the requirement ids of each test into the JUnit report, for tools/dashboard.py."""
    for item in items:
        for mark in item.iter_markers("req"):
            item.user_properties.extend(("req", req) for req in mark.args)
