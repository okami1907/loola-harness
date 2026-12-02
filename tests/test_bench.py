from bench.meter import prefix_kept, request_parts


def test_prefix_kept_is_one_for_append_only_and_drops_on_rewrite() -> None:
    first = request_parts({"tools": [1], "messages": [{"a": 1}, {"b": 2}]})
    appended = request_parts({"tools": [1], "messages": [{"a": 1}, {"b": 2}, {"c": 3}]})
    rewritten = request_parts({"tools": [1], "messages": [{"a": 1}, {"summary": 0}]})
    assert prefix_kept(first, appended) == 1.0
    assert 0 < prefix_kept(first, rewritten) < 1
    assert prefix_kept(first, request_parts({"tools": [2], "messages": [{"a": 1}]})) == 0
