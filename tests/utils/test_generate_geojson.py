import pytest
from unittest.mock import patch, MagicMock
import requests
from pathlib import Path
from utils.generate_geojson import getData, convertData, writeToFile

@patch('utils.generate_geojson.requests')
def test_getData_success(mock_requests):
    # Arrange: stub the response of requests.get().json()
    mock_response = mock_requests.get.return_value
    expected_data = [{"id": 1, "name": "Alice"}, {"id": 2, "name": "Bob"}]
    mock_response.json.return_value = expected_data
    url = "http://example.com/api"

    # Act
    result = getData(url)

    # Assert
    assert result == expected_data
    mock_requests.get.assert_called_once_with(url)

@patch('utils.generate_geojson.requests')
def test_getData_propagates_exception(mock_requests):
    # Arrange: make requests.get raise an exception
    mock_requests.get.side_effect = Exception("network error")
    url = "http://example.com/fail"

    # Act / Assert
    try:
        getData(url)
    except Exception as exc:
        assert "network error" in str(exc)
    else:
        raise AssertionError("Expected exception was not raised")

def test_convertData_happy_path():
    data = [
        {
            "longitude": "-122.42",
            "latitude": "37.77",
            "applicant": "Joe's Diner",
            "fooditems": "Burgers, Fries",
            "address": "123 Main St",
        },
        {
            "longitude": "-122.43",
            "latitude": "37.78",
        },
    ]
    result = convertData(data)

    assert isinstance(result, list)
    assert len(result) == 2

    feature0 = result[0]
    assert feature0["type"] == "Feature"
    assert feature0["geometry"]["type"] == "Point"
    assert feature0["geometry"]["coordinates"] == [-122.42, 37.77]

    props0 = feature0["properties"]
    assert props0["name"] == "Joe's Diner"
    assert props0["marker-symbol"] == "restaurant"
    assert props0["marker-size"] == "medium"
    assert props0["marker-color"] == "#CC0033"
    assert props0["fooditems"] == "Burgers, Fries"
    assert props0["address"] == "123 Main St"

    feature1 = result[1]
    props1 = feature1["properties"]
    assert props1["name"] == ""
    assert props1["fooditems"] == ""
    assert props1["address"] == ""

def test_convertData_skip_missing_coords():
    data = [
        {"longitude": "-122.5", "applicant": "Missing lat"},
        {"latitude": "37.7", "applicant": "Missing lon"},
        {"applicant": "No coords"},
        {"longitude": "-122.5", "latitude": "37.7", "applicant": "Valid"},
    ]
    result = convertData(data)

    assert len(result) == 1
    assert result[0]["properties"]["name"] == "Valid"
    assert result[0]["geometry"]["coordinates"] == [-122.5, 37.7]

def test_convertData_custom_marker_params():
    data = [
        {"longitude": "0", "latitude": "0"},
    ]
    result = convertData(data, msymbol="cafe", msize="large")
    props = result[0]["properties"]
    assert props["marker-symbol"] == "cafe"
    assert props["marker-size"] == "large"

def test_writeToFile_creates_file_and_content(tmp_path, capsys):
    # Arrange: sample feature list
    sample_data = [
        {
            "type": "Feature",
            "geometry": {
                "type": "Point",
                "coordinates": [-122.4194, 37.7749]
            },
            "properties": {
                "name": "Test Truck",
                "marker-symbol": "restaurant",
                "marker-size": "medium",
                "marker-color": "#CC0033",
                "fooditems": "tacos",
                "address": "123 Market St"
            }
        }
    ]
    output_file = tmp_path / "out.geojson"
    # Act
    writeToFile(sample_data, filename=str(output_file))
    captured = capsys.readouterr()
    # Assert: stdout contains the expected message
    assert "Geojson generated" in captured.out
    # Assert: file was created and contains expected JSON fragments
    assert output_file.is_file()
    text = output_file.read_text()
    assert '"type": "FeatureCollection"' in text
    assert '"crs": {' in text
    assert '"name": "urn:ogc:def:crs:OGC:1.3:CRS84"' in text
    assert '"features": [' in text
    assert '"name": "Test Truck"' in text
    assert '"fooditems": "tacos"' in text
    assert '"address": "123 Market St"' in text

def test_writeToFile_handles_empty_data(tmp_path, capsys):
    # Arrange: empty feature list
    empty_data = []
    output_file = tmp_path / "empty.geojson"
    # Act
    writeToFile(empty_data, filename=str(output_file))
    captured = capsys.readouterr()
    # Assert: stdout contains the expected message
    assert "Geojson generated" in captured.out
    # Assert: file was created and contains an empty features array
    assert output_file.is_file()
    text = output_file.read_text()
    assert '"type": "FeatureCollection"' in text
    assert '"features": []' in text
