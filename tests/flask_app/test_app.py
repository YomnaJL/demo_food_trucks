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
def test_safe_check_index_happy_path(mock_es):
    # arrange: mock the indices.exists method to return True
    mock_es.indices = mock_es
    mock_es.exists.return_value = True

    # act
    result = safe_check_index('sfdata')

    # assert
    assert result is True
    mock_es.indices.exists.assert_called_once_with(index='sfdata')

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

@patch('flask_app.app.es')
def test_search_happy_path(mock_es, client):
    mock_es.search.return_value = {
        "hits": {
            "hits": [
                {
                    "_source": {
                        "applicant": "Test Truck",
                        "fooditems": "Cold Truck: Tacos, Burritos",
                        "dayshours": "9am-5pm",
                        "schedule": "Mon-Fri",
                        "address": "123 Test St",
                        "location": {
                            "latitude": "37.7749",
                            "longitude": "-122.4194"
                        }
                    }
                }
            ]
        }
    }
    response = client.get("/search?q=food")
    assert response.status_code == 200
    data = response.get_json()
    assert data["status"] == "success"
    assert data["hits"] == 1
    assert data["locations"] == 1
    trucks = data["trucks"]
    assert isinstance(trucks, list) and len(trucks) == 1
    truck = trucks[0]
    assert truck["name"] == "Test Truck"
    # format_fooditems lower‑cases and splits on ':'; first part contains "cold truck" so it drops it
    assert truck["fooditems"] == ["tacos, burritos"]
    assert truck["drinks"] is False
    branches = truck["branches"]
    assert isinstance(branches, list) and len(branches) == 1
    branch = branches[0]
    assert branch["hours"] == "9am-5pm"
    assert branch["schedule"] == "Mon-Fri"
    assert branch["address"] == "123 Test St"
    assert branch["location"]["coordinates"] == [-122.4194, 37.7749]

def test_search_missing_query(client):
    response = client.get("/search")
    assert response.status_code == 200
    data = response.get_json()
    assert data["status"] == "failure"
    assert "Please provide a query" in data["msg"]

@patch('flask_app.app.es')
def test_search_es_error(mock_es, client):
    mock_es.search.side_effect = Exception("boom")
    response = client.get("/search?q=anything")
    assert response.status_code == 500
    data = response.get_json()
    assert data["status"] == "failure"
    assert data["msg"] == "error in reaching elasticsearch"

def test_about_success(client):
    response = client.get('/about')
    assert response.status_code == 200

@patch('flask_app.app.es')
def test_menu_error_json(mock_es, client):
    # Simulate Elasticsearch throwing a generic exception
    mock_es.search.side_effect = Exception("elastic failure")
    response = client.get('/menu?format=json')
    assert response.status_code == 500
    data = response.get_json()
    assert data["status"] == "failure"
    assert "Unable to retrieve menu items" in data["msg"]
    # The error message should contain the original exception text
    assert "elastic failure" in data["error"]

@patch('flask_app.app.es')
def test_menu_success_json(mock_es, client):
    # Mock Elasticsearch response with a couple of trucks and their fooditems
    mock_es.search.return_value = {
        "hits": {
            "hits": [
                {"_source": {"fooditems": "Tacos: Beef, Chicken"}},
                {"_source": {"fooditems": "Burgers: Beef"}}
            ]
        }
    }

    response = client.get('/menu?format=json')
    assert response.status_code == 200

    data = response.get_json()
    # Verify overall status fields
    assert data["status"] == "success"
    # Four distinct food items after processing: beef, tacos, chicken, burgers
    assert data["total_unique_items"] == 4
    assert data["showing"] == 4

    menu_list = data["menu_list"]
    assert isinstance(menu_list, list)
    # The top item should be Beef with a count of 2
    top_item = menu_list[0]
    assert top_item["name"] == "Beef"
    assert top_item["count"] == 2

    # Ensure all expected items are present (order beyond the first is not critical)
    names = {item["name"] for item in menu_list}
    assert names == {"Beef", "Tacos", "Chicken", "Burgers"}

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
def test_stats_success_json(mock_es):
    # Mock the Elasticsearch aggregation response
    mock_es.search.return_value = {
        "aggregations": {
            "unique_trucks": {"value": 7},
            "total_locations": {"value": 21}
        }
    }
    # Create a request context that includes ?format=json
    with app.test_request_context("/stats?format=json"):
        response = stats()
        assert response.status_code == 200
        data = response.get_json()
        assert data["status"] == "success"
        assert data["total_trucks"] == 7
        assert data["total_locations"] == 21
        assert data["index"] == "sfdata"

@patch('flask_app.app.es')
def test_stats_success_html(mock_es, client):
    mock_es.search.return_value = {
        "aggregations": {
            "unique_trucks": {"value": 4},
            "total_locations": {"value": 12}
        }
    }
    response = client.get("/stats")
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    # The HTML template includes a heading with this exact text
    assert "Application Statistics" in html
    # Ensure the rendered stats reflect the mocked data
    assert "4" in html
    assert "12" in html

@patch('flask_app.app.es')
def test_stats_failure_json(mock_es, client):
    mock_es.search.side_effect = Exception("boom")
    response = client.get("/stats?format=json")
    assert response.status_code == 500
    data = response.get_json()
    assert data["status"] == "failure"
    assert data["msg"] == "Unable to retrieve stats"
    assert "boom" in data["error"]

@patch('flask_app.app.es')
def test_random_truck_success(mock_es, client):
    mock_es.search.return_value = {
        'hits': {
            'total': 1,
            'hits': [
                {
                    '_source': {
                        'applicant': 'Test Truck',
                        'fooditems': 'Tacos: Burritos',
                        'address': '123 Main St',
                        'location': {'latitude': '37.7749', 'longitude': '-122.4194'},
                        'dayshours': 'Mon-Fri 9-5',
                        'schedule': 'Weekdays'
                    }
                }
            ]
        }
    }
    resp = client.get('/random?format=json')
    assert resp.status_code == 200
    data = resp.get_json()
    assert data['status'] == 'success'
    truck = data['truck']
    assert truck['name'] == 'Test Truck'
    assert truck['fooditems'] == ['tacos', 'burritos']
    assert truck['address'] == '123 Main St'
    assert truck['location'] == {'latitude': '37.7749', 'longitude': '-122.4194'}
    assert truck['hours'] == 'Mon-Fri 9-5'
    assert truck['schedule'] == 'Weekdays'

@patch('flask_app.app.es')
def test_random_truck_no_trucks(mock_es, client):
    mock_es.search.return_value = {
        'hits': {
            'total': 0,
            'hits': []
        }
    }
    resp = client.get('/random?format=json')
    assert resp.status_code == 200
    data = resp.get_json()
    assert data['status'] == 'failure'
    assert data['msg'] == 'No trucks found'

@patch('flask_app.app.es')
def test_random_truck_es_exception(mock_es, client):
    mock_es.search.side_effect = Exception('boom')
    resp = client.get('/random?format=json')
    assert resp.status_code == 500
    data = resp.get_json()
    assert data['status'] == 'failure'
    assert data['msg'] == 'Unable to get random truck'

@patch('flask_app.app.es')
def test_filter_trucks_happy_path(mock_es, client):
    fake_hits = [
        {
            "_source": {
                "applicant": "Truck A",
                "fooditems": "Pizza: cheese, tomato",
                "location": {"latitude": "37.1", "longitude": "-122.1"},
                "dayshours": "9-5",
                "address": "123 Main St"
            }
        },
        {
            "_source": {
                "applicant": "Truck B",
                "fooditems": "Pizza: pepperoni",
                "location": {"latitude": "37.2", "longitude": "-122.2"}
            }
        }
    ]
    mock_es.search.return_value = {"hits": {"hits": fake_hits}}

    resp = client.get("/filter?cuisine=Pizza&format=json")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["status"] == "success"
    assert data["cuisine"] == "Pizza"
    assert data["count"] == 2

    # Sort trucks by name for deterministic assertions
    trucks = sorted(data["trucks"], key=lambda x: x["name"])
    assert trucks[0]["name"] == "Truck A"
    assert trucks[0]["fooditems"] == ["pizza", "cheese, tomato"]
    assert len(trucks[0]["branches"]) == 1
    branch_a = trucks[0]["branches"][0]
    assert branch_a["hours"] == "9-5"
    assert branch_a["address"] == "123 Main St"
    assert branch_a["location"] == {"latitude": "37.1", "longitude": "-122.1"}

    assert trucks[1]["name"] == "Truck B"
    assert trucks[1]["fooditems"] == ["pizza", "pepperoni"]
    assert len(trucks[1]["branches"]) == 1
    branch_b = trucks[1]["branches"][0]
    assert branch_b["hours"] == "NA"
    assert branch_b["address"] == "NA"
    assert branch_b["location"] == {"latitude": "37.2", "longitude": "-122.2"}

@patch('flask_app.app.es')
def test_filter_trucks_missing_cuisine(mock_es, client):
    resp = client.get("/filter?format=json")
    assert resp.status_code == 400
    data = resp.get_json()
    assert data["status"] == "failure"
    assert "cuisine" in data["msg"].lower()

@patch('flask_app.app.es')
def test_filter_trucks_es_error(mock_es, client):
    # Simulate an Elasticsearch failure by raising a generic exception
    mock_es.search.side_effect = Exception('elasticsearch down')
    resp = client.get("/filter?cuisine=Pizza&format=json")
    assert resp.status_code == 500
    data = resp.get_json()
    assert data["status"] == "failure"
    assert "unable to filter" in data["msg"].lower()
