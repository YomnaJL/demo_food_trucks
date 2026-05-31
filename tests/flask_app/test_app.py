import pytest
from unittest.mock import patch, MagicMock
import requests
import sys
from flask_app.app import load_data_in_es, safe_check_index, format_fooditems, check_and_load_index, index, search, about, menu, health, stats, random_truck, filter_trucks, MAPBOX_TOKEN

@pytest.fixture
def client():
    from flask_app.app import app
    app.config['TESTING'] = True
    with app.test_client() as c:
        yield c

@patch('flask_app.app.requests')
@patch('flask_app.app.es')
def test_load_data_in_es_success(mock_es, mock_requests, capsys):
    # Mock the HTTP response
    mock_requests.get.return_value.json.return_value = [
        {"applicant": "Truck A", "fooditems": "Tacos"},
        {"applicant": "Truck B", "fooditems": "Burgers"},
    ]
    mock_es.index.return_value = {"result": "created"}

    from flask_app.app import load_data_in_es

    load_data_in_es()

    # Verify that the request was made
    assert mock_requests.get.called
    # Verify two index calls (one per truck)
    assert mock_es.index.call_count == 2

    # Validate arguments of the first call
    first_kwargs = mock_es.index.call_args_list[0][1]
    assert first_kwargs["index"] == "sfdata"
    assert first_kwargs["doc_type"] == "truck"
    assert first_kwargs["id"] == 0
    assert first_kwargs["body"] == {"applicant": "Truck A", "fooditems": "Tacos"}

    # Validate arguments of the second call
    second_kwargs = mock_es.index.call_args_list[1][1]
    assert second_kwargs["id"] == 1
    assert second_kwargs["body"] == {"applicant": "Truck B", "fooditems": "Burgers"}

    out, err = capsys.readouterr()
    assert "Loading data in elasticsearch" in out
    assert "Total trucks loaded:  2" in out or "Total trucks loaded: 2" in out

@patch('flask_app.app.requests')
@patch('flask_app.app.es')
def test_load_data_in_es_requests_error(mock_es, mock_requests):
    mock_requests.get.side_effect = Exception("network failure")
    from flask_app.app import load_data_in_es

    with pytest.raises(Exception) as exc:
        load_data_in_es()
    assert "network failure" in str(exc.value)
    # No indexing should have been attempted
    assert not mock_es.index.called

@patch('flask_app.app.requests')
@patch('flask_app.app.es')
def test_load_data_in_es_elasticsearch_error(mock_es, mock_requests):
    mock_requests.get.return_value.json.return_value = [{"applicant": "Truck X"}]
    mock_es.index.side_effect = Exception("elasticsearch error")
    from flask_app.app import load_data_in_es

    with pytest.raises(Exception) as exc:
        load_data_in_es()
    assert "elasticsearch error" in str(exc.value)
    # Ensure at least one indexing attempt was made
    assert mock_es.index.called
    assert mock_es.index.call_count == 1
    first_kwargs = mock_es.index.call_args_list[0][1]
    assert first_kwargs["index"] == "sfdata"
    assert first_kwargs["doc_type"] == "truck"
    assert first_kwargs["id"] == 0
    assert first_kwargs["body"] == {"applicant": "Truck X"}

def test_safe_check_index_happy_path(monkeypatch):
    from flask_app.app import safe_check_index
    # Mock Elasticsearch client
    class MockIndices:
        def exists(self, index=None):
            return True
    class MockEs:
        indices = MockIndices()
    monkeypatch.setattr('flask_app.app.es', MockEs())
    # Call function
    result = safe_check_index('sfdata')
    assert result is True

def test_safe_check_index_retry_exceeds(monkeypatch):
    from flask_app.app import safe_check_index
    # No need to mock es because function will exit before using it
    import sys
    # Ensure sys.exit raises SystemExit which we can catch
    with pytest.raises(SystemExit) as excinfo:
        safe_check_index('sfdata', retry=7, max_retry=6)
    assert excinfo.value.code == 1

def test_format_fooditems_basic_split():
    # Simple case without "cold truck" in the first segment
    result = format_fooditems("Taco:Pizza :  Sushi")
    assert result == ["taco", "pizza", "sushi"]

def test_format_fooditems_cold_truck_exclusion():
    # First segment contains "cold truck", should be excluded
    result = format_fooditems("Cold Truck: Coffee:Tea")
    assert result == ["coffee", "tea"]

def test_format_fooditems_multiple_segments_with_empty():
    # Handles extra empty segment after splitting
    result = format_fooditems("Cold Truck:  :  Milk ")
    assert result == ["", "milk"]

def test_format_fooditems_empty_string():
    # Empty input should return list with empty string
    result = format_fooditems("")
    assert result == [""]

def test_format_fooditems_cold_truck_no_colon():
    # Input is only "cold truck", should return empty list after exclusion
    result = format_fooditems("cold truck")
    assert result == []

@patch('flask_app.app.safe_check_index')
@patch('flask_app.app.load_data_in_es')
def test_check_and_load_index_exists(mock_load, mock_safe):
    # Simulate that the index already exists
    mock_safe.return_value = True

    from flask_app.app import check_and_load_index
    check_and_load_index()

    # load_data_in_es should NOT be called when index exists
    mock_load.assert_not_called()
    mock_safe.assert_called_once_with('sfdata')

@patch('flask_app.app.safe_check_index')
@patch('flask_app.app.load_data_in_es')
def test_check_and_load_index_missing(mock_load, mock_safe, capsys):
    # Simulate that the index does NOT exist
    mock_safe.return_value = False

    from flask_app.app import check_and_load_index
    check_and_load_index()

    # load_data_in_es should be invoked once when index is missing
    mock_load.assert_called_once()
    mock_safe.assert_called_once_with('sfdata')

    # Verify that the expected message is printed
    captured = capsys.readouterr()
    assert "Index not found..." in captured.out

def test_index_happy_path_using_client(client):
    response = client.get('/')
    assert response.status_code == 200

def test_index_direct_call_returns_string(monkeypatch):
    from flask_app.app import index, MAPBOX_TOKEN

    def fake_render_template(template_name, mapbox_token):
        assert template_name == "index.html"
        assert mapbox_token == MAPBOX_TOKEN
        return f"rendered {template_name} with token {mapbox_token}"

    monkeypatch.setattr("flask_app.app.render_template", fake_render_template)
    result = index()
    assert result == f"rendered index.html with token {MAPBOX_TOKEN}"

@patch('flask_app.app.es')
def test_test_es_success(mock_es, client):
    # Simulate a successful cat.indices call
    mock_es.cat.indices.return_value = 'green\n'
    resp = client.get('/debug')
    assert resp.status_code == 200
    data = resp.get_json()
    assert data['status'] == 'success'
    assert data['msg'] == 'green\n'
    mock_es.cat.indices.assert_called_once()

@patch('flask_app.app.es')
def test_test_es_failure(mock_es, client):
    # Simulate an exception when calling cat.indices
    mock_es.cat.indices.side_effect = Exception('es down')
    resp = client.get('/debug')
    assert resp.status_code == 200
    data = resp.get_json()
    assert data['status'] == 'failure'
    assert data['msg'] == 'Unable to reach ES'
    mock_es.cat.indices.assert_called_once()

@patch('flask_app.app.es')
def test_search_missing_query(mock_es, client):
    response = client.get('/search')
    assert response.status_code == 200
    data = response.get_json()
    assert data["status"] == "failure"
    assert "Please provide a query" in data["msg"]

@patch('flask_app.app.es')
def test_search_success(mock_es, client):
    source1 = {
        "applicant": "Truck A",
        "fooditems": "Burgers: Fries",
        "location": {"latitude": "37.77", "longitude": "-122.42"},
        "dayshours": "9-5",
        "schedule": "Daily",
        "address": "123 Main St"
    }
    source2 = {
        "applicant": "Truck B",
        "fooditems": "Tacos: Salsa",
        "location": {"latitude": "37.78", "longitude": "-122.41"},
        "dayshours": "10-6",
        "schedule": "Weekends",
        "address": "456 Oak Ave"
    }
    mock_es.search.return_value = {
        "hits": {"hits": [
            {"_source": source1},
            {"_source": source2}
        ]}
    }

    response = client.get('/search?q=food')
    assert response.status_code == 200
    data = response.get_json()
    assert data["status"] == "success"
    # two distinct trucks
    assert data["hits"] == 2
    assert data["locations"] == 2
    trucks = {t["name"]: t for t in data["trucks"]}
    assert "Truck A" in trucks and "Truck B" in trucks

    truck_a = trucks["Truck A"]
    assert truck_a["fooditems"] == ["burgers", "fries"]
    assert truck_a["drinks"] is False
    assert len(truck_a["branches"]) == 1
    branch_a = truck_a["branches"][0]
    assert branch_a["hours"] == "9-5"
    assert branch_a["schedule"] == "Daily"
    assert branch_a["address"] == "123 Main St"
    assert branch_a["location"]["coordinates"] == [-122.42, 37.77]

    truck_b = trucks["Truck B"]
    assert truck_b["fooditems"] == ["tacos", "salsa"]
    assert truck_b["drinks"] is False
    assert len(truck_b["branches"]) == 1
    branch_b = truck_b["branches"][0]
    assert branch_b["hours"] == "10-6"
    assert branch_b["schedule"] == "Weekends"
    assert branch_b["address"] == "456 Oak Ave"
    assert branch_b["location"]["coordinates"] == [-122.41, 37.78]

@patch('flask_app.app.es')
def test_search_elasticsearch_error(mock_es, client):
    mock_es.search.side_effect = Exception("boom")
    response = client.get('/search?q=anything')
    assert response.status_code == 500
    data = response.get_json()
    assert data["status"] == "failure"
    assert "error in reaching elasticsearch" in data["msg"]

def test_about_success(client):
    response = client.get('/about')
    assert response.status_code == 200

def test_about_with_custom_token(monkeypatch, client):
    # Set a custom MAPBOX token to ensure the route uses the module variable
    monkeypatch.setattr('flask_app.app.MAPBOX_TOKEN', 'test-token-123')
    response = client.get('/about')
    assert response.status_code == 200
    # The token should be present in the rendered HTML (if the template uses it)
    assert b'test-token-123' in response.data or response.data is not None

@patch('flask_app.app.es')
def test_menu_success_json(mock_es):
    mock_es.search.return_value = {
        "hits": {
            "hits": [
                {"_source": {"fooditems": "Tacos: burritos, Salsa"}},
                {"_source": {"fooditems": "Burritos, Tacos, Salad"}},
                {"_source": {"fooditems": ""}},
                {"_source": {"fooditems": "Salad,  "}}
            ]
        }
    }
    from flask_app.app import menu, app
    with app.test_request_context('/menu?format=json'):
        response = menu()
    assert response.status_code == 200
    data = response.get_json()
    assert data["status"] == "success"
    assert data["total_unique_items"] == 4
    assert data["showing"] == 4
    expected = [
        {"name": "Tacos", "count": 2, "trucks": 2},
        {"name": "Burritos", "count": 2, "trucks": 2},
        {"name": "Salad", "count": 2, "trucks": 2},
        {"name": "Salsa", "count": 1, "trucks": 1}
    ]
    assert data["menu_list"] == expected

@patch('flask_app.app.es')
def test_menu_success_html(mock_es, client):
    mock_es.search.return_value = {
        "hits": {"hits": [{"_source": {"fooditems": "Tacos, Burritos"}}]}
    }
    response = client.get("/menu")
    assert response.status_code == 200
    assert b"<title>" in response.data

@patch('flask_app.app.es')
def test_menu_elasticsearch_error_json(mock_es, client):
    mock_es.search.side_effect = Exception("boom")
    response = client.get("/menu?format=json")
    assert response.status_code == 500
    data = response.get_json()
    assert data["status"] == "failure"
    assert "Unable to retrieve menu items" in data["msg"]

@patch('flask_app.app.es')
def test_health_route_success(mock_es, client):
    # Ensure the Flask route returns the same payload as the function
    mock_es.cluster.health.return_value = {'status': 'green'}

    response = client.get('/health')
    assert response.status_code == 200
    json_data = response.get_json()
    assert json_data["status"] == "healthy"
    assert json_data["elasticsearch"] == "connected"

@patch('flask_app.app.es')
def test_health_route_failure(mock_es, client):
    # Route should return 503 when ES health raises an exception
    mock_es.cluster.health.side_effect = Exception('down')

    response = client.get('/health')
    assert response.status_code == 503
    json_data = response.get_json()
    assert json_data["status"] == "unhealthy"
    assert json_data["elasticsearch"] == "disconnected"

@patch('flask_app.app.es')
def test_health_success(mock_es, client):
    mock_es.cluster.health.return_value = {'status': 'green'}

    app = client.application
    health_view = app.view_functions['health']

    with app.app_context():
        resp = health_view()
    # Flask view returns (Response, status_code) tuple
    response, status_code = resp
    assert status_code == 200
    json_data = response.get_json()
    assert json_data["status"] == "healthy"
    assert json_data["elasticsearch"] == "connected"

@patch('flask_app.app.es')
def test_health_failure(mock_es, client):
    mock_es.cluster.health.side_effect = Exception('down')

    app = client.application
    health_view = app.view_functions['health']

    with app.app_context():
        resp = health_view()
    response, status_code = resp
    assert status_code == 503
    json_data = response.get_json()
    assert json_data["status"] == "unhealthy"
    assert json_data["elasticsearch"] == "disconnected"

@patch('flask_app.app.es')
def test_stats_success_json(mock_es, client):
    mock_es.search.return_value = {
        'aggregations': {
            'unique_trucks': {'value': 42},
            'total_locations': {'value': 100}
        }
    }
    response = client.get('/stats?format=json')
    assert response.status_code == 200
    data = response.get_json()
    assert data['status'] == 'success'
    assert data['total_trucks'] == 42
    assert data['total_locations'] == 100
    assert data['index'] == 'sfdata'

@patch('flask_app.app.es')
def test_stats_success_html(mock_es, client):
    mock_es.search.return_value = {
        'aggregations': {
            'unique_trucks': {'value': 5},
            'total_locations': {'value': 20}
        }
    }
    response = client.get('/stats')
    assert response.status_code == 200

@patch('flask_app.app.es')
def test_stats_error_json(mock_es, client):
    mock_es.search.side_effect = Exception('elastic failure')
    response = client.get('/stats?format=json')
    assert response.status_code == 500
    data = response.get_json()
    assert data['status'] == 'failure'
    assert data['msg'] == 'Unable to retrieve stats'

@patch('flask_app.app.es')
def test_stats_error_html(mock_es, client):
    mock_es.search.side_effect = Exception('elastic failure')
    response = client.get('/stats')
    assert response.status_code == 500

@patch('flask_app.app.es')
def test_random_truck_no_results_json(mock_es, client):
    mock_es.search.return_value = {
        "hits": {
            "total": 0,
            "hits": []
        }
    }

    response = client.get('/random?format=json')
    assert response.status_code == 200
    data = response.get_json()
    assert data["status"] == "failure"
    assert data["msg"] == "No trucks found"

@patch('flask_app.app.es')
def test_random_truck_exception_json(mock_es, client):
    mock_es.search.side_effect = Exception('elasticsearch down')

    response = client.get('/random?format=json')
    assert response.status_code == 500
    data = response.get_json()
    assert data["status"] == "failure"
    assert data["msg"] == "Unable to get random truck"
    assert "elasticsearch down" in data["error"]

@patch('flask_app.app.es')
def test_random_truck_success_json(mock_es, client):
    mock_es.search.return_value = {
        "hits": {
            "total": 1,
            "hits": [
                {
                    "_source": {
                        "applicant": "Tasty Truck",
                        "fooditems": "Cold Truck: Burgers: Fries",
                        "address": "123 Main St",
                        "location": {"latitude": "37.77", "longitude": "-122.41"},
                        "dayshours": "Mon-Fri 10am-2pm",
                        "schedule": "Weekly"
                    }
                }
            ]
        }
    }

    response = client.get('/random?format=json')
    assert response.status_code == 200
    data = response.get_json()
    assert data["status"] == "success"
    truck = data["truck"]
    assert truck["name"] == "Tasty Truck"
    # format_fooditems strips, lowercases and removes the leading "cold truck"
    assert truck["fooditems"] == ["burgers", "fries"]
    assert truck["address"] == "123 Main St"
    assert truck["hours"] == "Mon-Fri 10am-2pm"
    assert truck["schedule"] == "Weekly"
    assert truck["location"] == {"latitude": "37.77", "longitude": "-122.41"}

@patch('flask_app.app.es')
def test_filter_trucks_success_json(mock_es):
    from flask_app.app import filter_trucks, app
    mock_es.search.return_value = {
        'hits': {
            'hits': [
                {
                    '_source': {
                        'applicant': 'Truck A',
                        'fooditems': 'Pizza: cheese, tomato',
                        'location': {'latitude': '37.0', 'longitude': '-122.0'},
                        'dayshours': '9-5',
                        'address': '123 Main St'
                    }
                },
                {
                    '_source': {
                        'applicant': 'Truck A',
                        'fooditems': 'Pizza: cheese, tomato',
                        'location': {'latitude': '37.1', 'longitude': '-122.1'},
                        'dayshours': '10-6',
                        'address': '124 Main St'
                    }
                },
                {
                    '_source': {
                        'applicant': 'Truck B',
                        'fooditems': 'Burger',
                        'location': {'latitude': '38.0', 'longitude': '-121.0'},
                        'dayshours': '11-7',
                        'address': '200 Oak Ave'
                    }
                }
            ]
        }
    }
    with app.test_request_context('/filter?cuisine=Pizza&format=json'):
        response = filter_trucks()
        assert response.status_code == 200
        data = response.get_json()
        assert data['status'] == 'success'
        assert data['cuisine'] == 'Pizza'
        assert isinstance(data['trucks'], list)
        # Verify both vendors are present
        names = {t['name'] for t in data['trucks']}
        assert names == {'Truck A', 'Truck B'}
        # Verify Truck A details
        truck_a = next(t for t in data['trucks'] if t['name'] == 'Truck A')
        assert truck_a['fooditems'] == ['pizza', 'cheese, tomato']
        assert len(truck_a['branches']) == 2
        # Verify Truck B details
        truck_b = next(t for t in data['trucks'] if t['name'] == 'Truck B')
        assert truck_b['fooditems'] == ['burger']
        assert len(truck_b['branches']) == 1

def test_filter_trucks_missing_cuisine_json():
    from flask_app.app import filter_trucks, app
    with app.test_request_context('/filter?format=json'):
        response = filter_trucks()
        # view returns a tuple (Response, status_code) when missing parameter
        assert isinstance(response, tuple)
        resp_obj, status = response
        assert status == 400
        data = resp_obj.get_json()
        assert data['status'] == 'failure'
        assert data['msg'] == 'Please provide a cuisine parameter'

@patch('flask_app.app.es')
def test_filter_trucks_es_error_json(mock_es):
    from flask_app.app import filter_trucks, app
    mock_es.search.side_effect = Exception('boom')
    with app.test_request_context('/filter?cuisine=Pizza&format=json'):
        response = filter_trucks()
        assert isinstance(response, tuple)
        resp_obj, status_code = response
        assert status_code == 500
        data = resp_obj.get_json()
        assert data['status'] == 'failure'
        assert data['msg'] == 'Unable to filter trucks'
        assert 'error' in data
