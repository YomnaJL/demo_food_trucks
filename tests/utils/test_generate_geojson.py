import pytest
from unittest.mock import patch, MagicMock
import requests
from pathlib import Path
from utils.generate_geojson import getData, convertData, writeToFile

@patch('utils.generate_geojson.requests')
def test_getData_success_returns_json(mock_requests):
    expected = [{"id": 1, "name": "test"}]
    mock_response = mock_requests.get.return_value
    mock_response.json.return_value = expected

    result = getData("http://example.com/data.json")
    assert result is expected
    mock_requests.get.assert_called_once_with("http://example.com/data.json")

@patch('utils.generate_geojson.requests')
def test_getData_none_url(mock_requests):
    expected = {"empty": True}
    mock_response = mock_requests.get.return_value
    mock_response.json.return_value = expected

    result = getData(None)
    assert result == expected
    mock_requests.get.assert_called_once_with(None)

@patch('utils.generate_geojson.requests')
def test_getData_empty_string_url(mock_requests):
    expected = []
    mock_response = mock_requests.get.return_value
    mock_response.json.return_value = expected

    result = getData("")
    assert result == expected
    mock_requests.get.assert_called_once_with("")

@patch('utils.generate_geojson.requests')
def test_getData_numeric_url(mock_requests):
    expected = {"num": 42}
    mock_response = mock_requests.get.return_value
    mock_response.json.return_value = expected

    result = getData(0)
    assert result == expected
    mock_requests.get.assert_called_once_with(0)

@patch('utils.generate_geojson.requests')
def test_getData_raises_when_requests_fails(mock_requests):
    mock_requests.get.side_effect = Exception("network failure")
    with pytest.raises(Exception) as excinfo:
        getData("http://badhost/")
    assert "network failure" in str(excinfo.value)
    mock_requests.get.assert_called_once_with("http://badhost/")

@patch('utils.generate_geojson.requests')
def test_getData_propagates_json_error(mock_requests):
    mock_response = mock_requests.get.return_value
    mock_response.json.side_effect = ValueError("invalid json")
    with pytest.raises(ValueError) as excinfo:
        getData("http://example.com/bad.json")
    assert "invalid json" in str(excinfo.value)
    mock_requests.get.assert_called_once_with("http://example.com/bad.json")

def test_convertData_happy_path():
    mod = __import__('utils.generate_geojson', fromlist=['convertData'])
    convertData = mod.convertData
    sample_data = [
        {
            "longitude": "-122.42",
            "latitude": "37.77",
            "applicant": "Food Truck A",
            "fooditems": "Tacos, Burritos",
            "address": "123 Market St"
        },
        {
            "longitude": "-122.43",
            "latitude": "37.78",
            "applicant": "Food Truck B",
            "fooditems": "Pizza",
            "address": "456 Mission St"
        }
    ]
    result = convertData(sample_data)
    assert isinstance(result, list)
    assert len(result) == 2
    for idx, original in enumerate(sample_data):
        feature = result[idx]
        assert feature["type"] == "Feature"
        assert feature["geometry"]["type"] == "Point"
        assert feature["geometry"]["coordinates"] == [float(original["longitude"]), float(original["latitude"])]
        props = feature["properties"]
        assert props["name"] == original["applicant"]
        assert props["marker-symbol"] == "restaurant"
        assert props["marker-size"] == "medium"
        assert props["marker-color"] == "#CC0033"
        assert props["fooditems"] == original["fooditems"]
        assert props["address"] == original["address"]

def test_convertData_filters_missing_coords():
    mod = __import__('utils.generate_geojson', fromlist=['convertData'])
    convertData = mod.convertData
    mixed_data = [
        {"longitude": "-122.42", "latitude": "37.77", "applicant": "OnlyValid"},
        {"longitude": "-122.43", "applicant": "MissingLat"},
        {"latitude": "37.78", "applicant": "MissingLon"},
        {"applicant": "MissingBoth"}
    ]
    result = convertData(mixed_data)
    assert len(result) == 1
    feature = result[0]
    assert feature["properties"]["name"] == "OnlyValid"
    assert feature["geometry"]["coordinates"] == [float("-122.42"), float("37.77")]

def test_convertData_custom_symbols():
    mod = __import__('utils.generate_geojson', fromlist=['convertData'])
    convertData = mod.convertData
    data = [
        {
            "longitude": "1",
            "latitude": "2",
            "applicant": "Custom",
            "fooditems": "Snacks",
            "address": "Nowhere"
        }
    ]
    result = convertData(data, msymbol="cafe", msize="large")
    assert len(result) == 1
    props = result[0]["properties"]
    assert props["marker-symbol"] == "cafe"
    assert props["marker-size"] == "large"
    # unchanged defaults
    assert props["marker-color"] == "#CC0033"
    assert props["name"] == "Custom"
    assert props["fooditems"] == "Snacks"
    assert props["address"] == "Nowhere"

def test_writeToFile_happy_path(tmp_path, capsys):
    sample_data = [
        {
            "type": "Feature",
            "geometry": {
                "type": "Point",
                "coordinates": [-122.4, 37.7]
            },
            "properties": {
                "name": "Test Truck",
                "marker-symbol": "restaurant",
                "marker-size": "medium",
                "marker-color": "#CC0033",
                "fooditems": "tacos",
                "address": "123 Sample St"
            }
        },
        {
            "type": "Feature",
            "geometry": {
                "type": "Point",
                "coordinates": [-122.5, 37.8]
            },
            "properties": {
                "name": "Another Truck",
                "marker-symbol": "restaurant",
                "marker-size": "medium",
                "marker-color": "#CC0033",
                "fooditems": "burritos",
                "address": "456 Example Ave"
            }
        }
    ]

    out_file = tmp_path / "out.geojson"
    writeToFile(sample_data, filename=str(out_file))

    # Verify printed message
    captured = capsys.readouterr()
    assert "Geojson generated" in captured.out

    # Verify file exists and JSON content matches expected structure
    with open(out_file, "r") as f:
        file_content = f.read()

    json_mod = writeToFile.__globals__["json"]
    parsed = json_mod.loads(file_content)

    expected = {
        "type": "FeatureCollection",
        "crs": {
            "type": "name",
            "properties": {
                "name": "urn:ogc:def:crs:OGC:1.3:CRS84"
            },
        },
        "features": sample_data,
    }

    assert parsed == expected

def test_writeToFile_empty_data(tmp_path):
    empty_data = []

    out_file = tmp_path / "empty.geojson"
    writeToFile(empty_data, filename=str(out_file))

    json_mod = writeToFile.__globals__["json"]
    with open(out_file, "r") as f:
        result = json_mod.load(f)

    assert result["type"] == "FeatureCollection"
    assert isinstance(result["crs"], dict)
    assert result["features"] == []
