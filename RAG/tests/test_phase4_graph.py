from graph.workflow import AURAGraph


def test_graph_general_chat():
    graph = AURAGraph()
    result = graph.ask("Hello")
    assert result["answer"]
    assert result["intent"] == "general"


def test_graph_requires_no_workspace():
    graph = AURAGraph()
    result = graph.ask("Hello, how are you?")
    assert result["answer"]
    assert result["sources"] == []
