import pytest
from unittest.mock import patch, MagicMock
import requests
import importlib
from flask_app.app import load_data_in_es, safe_check_index, format_fooditems, check_and_load_index, index, search, about, menu, health, stats, random_truck, filter_trucks, app, MAPBOX_TOKEN

@pytest.fixture
def client():
    from flask_app.app import app
    app.config['TESTING'] = True
    with app.test_client() as c:
        yield c

@patch('flask_app.app.es')
@patch('flask_app.app.requests')
def test_load_data_in_es_happy(mock_requests, mock_es, capsys):
    # arrange fake response
    fake_data = [{'name': 'Truck A'}, {'name': 'Truck B'}]
    mock_response = mock_requests.get.return_value
    mock_response.json.return_value = fake_data

    # act
    from flask_app.app import load_data_in_es
    load_data_in_es()

    # assert requests called with correct URL
    mock_requests.get.assert_called_once_with(
        "http://data.sfgov.org/resource/rqzj-sfat.json"
    )
    # assert es.index called for each item with correct arguments
    for i, item in enumerate(fake_data):
        mock_es.index.assert_any_call(
            index="sfdata",
            doc_type="truck",
            id=i,
            body=item
        )
    # assert output contains expected messages
    out, _ = capsys.readouterr()
    assert "Loading data in elasticsearch ..." in out
    assert "Total trucks loaded:  2" in out

@patch('flask_app.app.es')
@patch('flask_app.app.requests')
def test_load_data_in_es_empty(mock_requests, mock_es, capsys):
    # arrange empty data set
    mock_response = mock_requests.get.return_value
    mock_response.json.return_value = []

    # act
    from flask_app.app import load_data_in_es
    load_data_in_es()

    # assert no indexing performed
    mock_es.index.assert_not_called()
    # assert output reflects zero items loaded
    out, _ = capsys.readouterr()
    assert "Loading data in elasticsearch ..." in out
    assert "Total trucks loaded:  0" in out

@patch('flask_app.app.es')
def test_safe_check_index_success_true(mock_es):
    mock_es.indices.exists.return_value = True
    from flask_app.app import safe_check_index
    assert safe_check_index('test-index') is True
    mock_es.indices.exists.assert_called_once_with(index='test-index')

@patch('flask_app.app.es')
def test_safe_check_index_success_false(mock_es):
    mock_es.indices.exists.return_value = False
    from flask_app.app import safe_check_index
    assert safe_check_index('another-index') is False
    mock_es.indices.exists.assert_called_once_with(index='another-index')

def test_safe_check_index_retry_exceeded():
    from flask_app.app import safe_check_index
    with pytest.raises(SystemExit) as exc_info:
        safe_check_index('idx', retry=7, max_retry=6)
    assert exc_info.value.code == 1

@patch('flask_app.app.es')
def test_safe_check_index_negative_retry(mock_es):
    # retry is negative, should still attempt the existence check once
    mock_es.indices.exists.return_value = False
    from flask_app.app import safe_check_index
    result = safe_check_index('neg-index', retry=-1, max_retry=6)
    assert result is False
    mock_es.indices.exists.assert_called_once_with(index='neg-index')

@patch('flask_app.app.es')
def test_safe_check_index_empty_index(mock_es):
    # Empty string as index name should be passed through unchanged
    mock_es.indices.exists.return_value = True
    from flask_app.app import safe_check_index
    result = safe_check_index('', retry=1, max_retry=6)
    assert result is True
    mock_es.indices.exists.assert_called_once_with(index='')

@patch('flask_app.app.es')
def test_safe_check_index_zero_max_retry(mock_es):
    # retry starts at 1, max_retry set to 0 triggers immediate exit
    from flask_app.app import safe_check_index
    with pytest.raises(SystemExit) as exc_info:
        safe_check_index('idx-zero', retry=1, max_retry=0)
    assert exc_info.value.code == 1
    # No attempt to check existence should be made
    mock_es.indices.exists.assert_not_called()

def test_format_fooditems_cold_truck_branch():
    input_str = "Cold Truck: Tacos, Pizza"
    expected = ["tacos, pizza"]
    assert format_fooditems(input_str) == expected

def test_format_fooditems_non_cold_truck_branch():
    input_str = "Food Truck: Burgers"
    expected = ["food truck", "burgers"]
    assert format_fooditems(input_str) == expected

def test_format_fooditems_multiple_colons_and_whitespace():
    input_str = "  Cold Truck  :  iced coffee  :   "
    expected = ["iced coffee", ""]
    assert format_fooditems(input_str) == expected

def test_format_fooditems_empty_string():
    input_str = ""
    expected = [""]
    assert format_fooditems(input_str) == expected

def test_format_fooditems_cold_truck_not_first():
    input_str = "Vendor: Cold Truck: Taco"
    expected = ["vendor", "cold truck", "taco"]
    assert format_fooditems(input_str) == expected

@patch('flask_app.app.load_data_in_es')
@patch('flask_app.app.safe_check_index')
def test_check_and_load_index_no_load(mock_safe_check_index, mock_load_data_in_es):
    mock_safe_check_index.return_value = True
    from flask_app.app import check_and_load_index
    check_and_load_index()
    mock_load_data_in_es.assert_not_called()

@patch('flask_app.app.load_data_in_es')
@patch('flask_app.app.safe_check_index')
def test_check_and_load_index_triggers_load(mock_safe_check_index, mock_load_data_in_es, capsys):
    mock_safe_check_index.return_value = False
    from flask_app.app import check_and_load_index
    check_and_load_index()
    mock_load_data_in_es.assert_called_once()
    captured = capsys.readouterr()
    assert "Index not found..." in captured.out

def test_index_success(client):
    response = client.get('/')
    assert response.status_code == 200

def test_index_with_empty_token(monkeypatch):
    # Reload the module after clearing the env var to ensure MAPBOX_TOKEN is ''
    monkeypatch.delenv('MAPBOX_TOKEN', raising=False)
    module = importlib.import_module('flask_app.app')
    importlib.reload(module)
    # Use the Flask test client from the reloaded module
    with module.app.test_client() as test_client:
        resp = test_client.get('/')
        assert resp.status_code == 200

@patch('flask_app.app.es')
def test_test_es_success(mock_es, client):
    # Simulate a successful call to es.cat.indices()
    mock_es.cat.indices.return_value = "green"
    response = client.get('/debug')
    assert response.status_code == 200
    data = response.get_json()
    assert data["status"] == "success"
    assert data["msg"] == "green"

@patch('flask_app.app.es')
def test_test_es_failure(mock_es, client):
    # Simulate an exception when calling es.cat.indices()
    mock_es.cat.indices.side_effect = Exception('connection error')
    response = client.get('/debug')
    assert response.status_code == 200
    data = response.get_json()
    assert data["status"] == "failure"
    assert data["msg"] == "Unable to reach ES"

def test_search_no_query_param(client):
    response = client.get("/search")
    assert response.status_code == 200
    data = response.get_json()
    assert data["status"] == "failure"
    assert "Please provide a query" in data["msg"]

@patch("flask_app.app.es")
def test_search_success_with_location(mock_es, client):
    # Mock Elasticsearch response with two hits: one with location, one without
    mock_es.search.return_value = {
        "hits": {
            "hits": [
                {
                    "_source": {
                        "applicant": "Vendor A",
                        "fooditems": "Taco:Burrito",
                        "dayshours": "9am-5pm",
                        "schedule": "Mon-Fri",
                        "address": "123 Main St",
                        "location": {
                            "latitude": "37.7749",
                            "longitude": "-122.4194"
                        }
                    }
                },
                {
                    "_source": {
                        "applicant": "Vendor B",
                        "fooditems": "COLD TRUCK:Ice Cream",
                        "dayshours": "10am-4pm",
                        "schedule": "Sat",
                        "address": "456 Side St"
                        # No location key – should be skipped
                    }
                }
            ]
        }
    }

    response = client.get("/search?q=Taco")
    assert response.status_code == 200
    data = response.get_json()
    assert data["status"] == "success"
    # Only Vendor A should appear because Vendor B lacks location
    assert data["hits"] == 1
    assert data["locations"] == 1
    trucks = data["trucks"]
    assert isinstance(trucks, list) and len(trucks) == 1
    vendor = trucks[0]
    assert vendor["name"] == "Vendor A"
    # format_fooditems splits on ":" and lower‑cases
    assert vendor["fooditems"] == ["taco", "burrito"]
    assert vendor["drinks"] is False
    # Verify branch info
    assert isinstance(vendor["branches"], list) and len(vendor["branches"]) == 1
    branch = vendor["branches"][0]
    assert branch["hours"] == "9am-5pm"
    assert branch["schedule"] == "Mon-Fri"
    assert branch["address"] == "123 Main St"
    # Coordinates should be [longitude, latitude] as floats
    assert branch["location"]["coordinates"] == [-122.4194, 37.7749]

@patch("flask_app.app.es")
def test_search_elasticsearch_error(mock_es, client):
    mock_es.search.side_effect = Exception("connection failed")
    response = client.get("/search?q=anything")
    assert response.status_code == 500
    data = response.get_json()
    assert data["status"] == "failure"
    assert "error in reaching elasticsearch" in data["msg"]

def test_about_success(client):
    response = client.get("/about")
    assert response.status_code == 200

def test_about_does_not_expose_mapbox_token(client):
    response = client.get("/about")
    # The template does not render the MAPBOX_TOKEN, so it should not appear in the HTML.
    assert b'test-token-123' not in response.data

@patch('flask_app.app.es')
def test_menu_success_json(mock_es, client):
    # Mock Elasticsearch to return a few documents with varied fooditems strings
    mock_es.search.return_value = {
        'hits': {
            'hits': [
                {'_source': {'fooditems': 'Tacos: Burritos, Pizza'}},
                {'_source': {'fooditems': 'Sushi: Cold Truck, Ramen'}},
                {'_source': {'fooditems': ''}}  # should be ignored
            ]
        }
    }
    response = client.get('/menu?format=json')
    assert response.status_code == 200
    data = response.get_json()
    assert data['status'] == 'success'
    # Expect six distinct items, each counted once
    expected_names = {'Tacos', 'Burritos', 'Pizza', 'Sushi', 'Cold Truck', 'Ramen'}
    returned_names = {item['name'] for item in data['menu_list']}
    assert returned_names == expected_names
    assert data['total_unique_items'] == len(expected_names)
    assert data['showing'] == len(expected_names)

@patch('flask_app.app.es')
def test_menu_error_json(mock_es, client):
    # Force Elasticsearch search to raise an exception
    mock_es.search.side_effect = Exception('boom')
    response = client.get('/menu?format=json')
    assert response.status_code == 500
    data = response.get_json()
    assert data['status'] == 'failure'
    assert 'Unable to retrieve menu items' in data['msg']

@patch('flask_app.app.es')
def test_health_success(mock_es):
    # Simulate a successful Elasticsearch cluster health check
    mock_es.cluster.health.return_value = {'status': 'green'}

    from flask_app.app import health, app
    with app.test_request_context():
        response, status_code = health()
        assert status_code == 200
        json_data = response.get_json()
        assert json_data == {
            "status": "healthy",
            "service": "SF Food Trucks API",
            "elasticsearch": "connected"
        }

@patch('flask_app.app.es')
def test_health_failure(mock_es):
    # Simulate a failing Elasticsearch cluster health check by raising an exception
    mock_es.cluster.health.side_effect = Exception('cluster down')

    from flask_app.app import health, app
    with app.test_request_context():
        response, status_code = health()
        assert status_code == 503
        json_data = response.get_json()
        assert json_data == {
            "status": "unhealthy",
            "service": "SF Food Trucks API",
            "elasticsearch": "disconnected"
        }

@patch('flask_app.app.es')
def test_stats_success_html(mock_es, client):
    mock_es.search.return_value = {
        "aggregations": {
            "unique_trucks": {"value": 12},
            "total_locations": {"value": 34}
        }
    }
    response = client.get('/stats')
    assert response.status_code == 200
    # HTML response; just ensure it is not JSON
    assert response.mimetype == 'text/html'

@patch('flask_app.app.es')
def test_stats_success_json(mock_es, client):
    mock_es.search.return_value = {
        "aggregations": {
            "unique_trucks": {"value": 7},
            "total_locations": {"value": 19}
        }
    }
    response = client.get('/stats?format=json')
    assert response.status_code == 200
    data = response.get_json()
    assert data["status"] == "success"
    assert data["total_trucks"] == 7
    assert data["total_locations"] == 19
    assert data["index"] == "sfdata"

@patch('flask_app.app.es')
def test_stats_error_json(mock_es, client):
    mock_es.search.side_effect = Exception('elasticsearch failure')
    response = client.get('/stats?format=json')
    assert response.status_code == 500
    data = response.get_json()
    assert data["status"] == "failure"
    assert "Unable to retrieve stats" in data["msg"]
    assert "elasticsearch failure" in data["error"]

@patch('flask_app.app.es')
def test_stats_error_html(mock_es, client):
    mock_es.search.side_effect = Exception('connection lost')
    response = client.get('/stats')
    assert response.status_code == 500
    # HTML error page; ensure content type is HTML
    assert response.mimetype == 'text/html'

@patch('flask_app.app.es')
def test_random_truck_no_hits_json(mock_es, client):
    mock_es.search.return_value = {"hits": {"total": 0, "hits": []}}
    response = client.get("/random?format=json")
    assert response.status_code == 200
    data = response.get_json()
    assert data["status"] == "failure"
    assert data["msg"] == "No trucks found"

@patch('flask_app.app.es')
def test_random_truck_exception_json(mock_es, client):
    mock_es.search.side_effect = Exception("Elasticsearch failure")
    response = client.get("/random?format=json")
    assert response.status_code == 500
    data = response.get_json()
    assert data["status"] == "failure"
    assert data["msg"] == "Unable to get random truck"
    assert "error" in data
    assert "Elasticsearch failure" in data["error"]

@patch('flask_app.app.es')
def test_random_truck_success_json(mock_es, client):
    # Mock a successful Elasticsearch response with one truck
    mock_es.search.return_value = {
        "hits": {
            "total": 1,
            "hits": [
                {
                    "_source": {
                        "applicant": "Tasty Truck",
                        "fooditems": "tacos: burritos",
                        "address": "123 Main St",
                        "location": {"latitude": "37.7749", "longitude": "-122.4194"},
                        "dayshours": "8am-5pm",
                        "schedule": "Mon-Fri"
                    }
                }
            ],
        }
    }
    response = client.get("/random?format=json")
    assert response.status_code == 200
    data = response.get_json()
    assert data["status"] == "success"
    truck = data["truck"]
    # fooditems are split by ':' and both parts are kept (lower‑cased)
    assert truck["fooditems"] == ["tacos", "burritos"]
    assert truck["name"] == "Tasty Truck"
    assert truck["address"] == "123 Main St"
    assert truck["hours"] == "8am-5pm"
    assert truck["schedule"] == "Mon-Fri"

@patch('flask_app.app.es')
def test_random_truck_success_html(mock_es, client):
    # Same payload as JSON test but requesting HTML rendering
    mock_es.search.return_value = {
        "hits": {
            "total": 1,
            "hits": [
                {
                    "_source": {
                        "applicant": "Tasty Truck",
                        "fooditems": "tacos: burritos",
                        "address": "123 Main St",
                        "location": {"latitude": "37.7749", "longitude": "-122.4194"},
                        "dayshours": "8am-5pm",
                        "schedule": "Mon-Fri"
                    }
                }
            ],
        }
    }
    response = client.get("/random")
    # HTML rendering should still return 200
    assert response.status_code == 200
    # Ensure the response is HTML (Flask defaults to text/html)
    assert b"Tasty Truck" in response.data

@patch('flask_app.app.es')
def test_random_truck_no_hits_html(mock_es, client):
    # Elasticsearch reports no trucks
    mock_es.search.return_value = {"hits": {"total": 0, "hits": []}}
    response = client.get("/random")
    assert response.status_code == 200
    # The error message appears in the rendered HTML
    assert b"No trucks found" in response.data

@patch('flask_app.app.es')
def test_random_truck_exception_html(mock_es, client):
    # Simulate an Elasticsearch failure when searching for a random truck
    mock_es.search.side_effect = Exception("Elasticsearch failure")
    response = client.get("/random")
    # The route should return a 500 status code for HTML rendering on exception
    assert response.status_code == 500
    # The rendered HTML contains the generic error message defined in the view
    assert b"Unable to get random truck" in response.data
    # The internal exception message should not be exposed in the HTML output
    assert b"Elasticsearch failure" not in response.data

def test_filter_trucks_missing_cuisine_html(client):
    response = client.get("/filter")
    assert response.status_code == 400
    # HTML response, body contains error indicator
    assert b"Please provide a cuisine parameter" in response.data

def test_filter_trucks_missing_cuisine_json(client):
    response = client.get("/filter?format=json")
    assert response.status_code == 400
    data = response.get_json()
    assert data["status"] == "failure"
    assert data["msg"] == "Please provide a cuisine parameter"

@patch('flask_app.app.es')
def test_filter_trucks_success_html(mock_es, client):
    mock_es.search.return_value = {
        "hits": {
            "hits": [
                {
                    "_source": {
                        "applicant": "Truck A",
                        "fooditems": "Sushi:Rolls",
                        "location": {"latitude": "37.77", "longitude": "-122.41"},
                        "dayshours": "9am-5pm",
                        "address": "123 Main St"
                    }
                },
                {
                    "_source": {
                        "applicant": "Truck B",
                        "fooditems": "Tacos",
                        "location": {"latitude": "37.78", "longitude": "-122.42"},
                        "dayshours": "10am-6pm",
                        "address": "456 Oak Ave"
                    }
                }
            ]
        }
    }

    response = client.get("/filter?cuisine=Sushi")
    assert response.status_code == 200
    # HTML path; just ensure we got a successful page
    assert b"Truck A" in response.data
    assert b"Truck B" in response.data
    # Ensure loops executed: both vendors present
    assert b"Sushi" in response.data or b"Tacos" in response.data

@patch('flask_app.app.es')
def test_filter_trucks_success_json(mock_es, client):
    mock_es.search.return_value = {
        "hits": {
            "hits": [
                {
                    "_source": {
                        "applicant": "Truck A",
                        "fooditems": "Sushi:Rolls",
                        "location": {"latitude": "37.77", "longitude": "-122.41"},
                        "dayshours": "9am-5pm",
                        "address": "123 Main St"
                    }
                },
                {
                    "_source": {
                        "applicant": "Truck B",
                        "fooditems": "Tacos",
                        "location": {"latitude": "37.78", "longitude": "-122.42"},
                        "dayshours": "10am-6pm",
                        "address": "456 Oak Ave"
                    }
                }
            ]
        }
    }

    response = client.get("/filter?cuisine=Sushi&format=json")
    assert response.status_code == 200
    data = response.get_json()
    assert data["status"] == "success"
    assert data["cuisine"] == "Sushi"
    assert data["count"] == 2
    names = {truck["name"] for truck in data["trucks"]}
    assert names == {"Truck A", "Truck B"}
    # Verify fooditems formatting
    for truck in data["trucks"]:
        if truck["name"] == "Truck A":
            assert truck["fooditems"] == ["sushi", "rolls"]
        if truck["name"] == "Truck B":
            assert truck["fooditems"] == ["tacos"]

@patch('flask_app.app.es')
def test_filter_trucks_elasticsearch_error(mock_es, client):
    mock_es.search.side_effect = Exception("ES failure")
    response = client.get("/filter?cuisine=Sushi&format=json")
    assert response.status_code == 500
    data = response.get_json()
    assert data["status"] == "failure"
    assert data["msg"] == "Unable to filter trucks"
    assert "ES failure" in data["error"]
