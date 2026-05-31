// Functions inlined from source (not require'd — avoids browser globals)

function formatHTMLforMarker(props) {
  var { name, hours, address } = props;
  var html =
    '<div class="marker-title">' +
    name +
    "</div>" +
    "<h4>Operating Hours</h4>" +
    "<span>" +
    hours +
    "</span>" +
    "<h4>Address</h4>" +
    "<span>" +
    address +
    "</span>";
  return html;
}

describe('formatHTMLforMarker', () => {
  beforeEach(() => {
    jest.clearAllMocks();
  });

  it('should return correctly formatted HTML for valid string props', () => {
    const props = {
      name: 'Food Truck',
      hours: '9am - 5pm',
      address: '123 Main St',
    };
    const expected =
      '<div class="marker-title">Food Truck</div>' +
      '<h4>Operating Hours</h4>' +
      '<span>9am - 5pm</span>' +
      '<h4>Address</h4>' +
      '<span>123 Main St</span>';
    const result = formatHTMLforMarker(props);
    expect(result).toBe(expected);
  });

  it('should coerce non‑string values to strings in the output', () => {
    const props = {
      name: 123,
      hours: 0,
      address: false,
    };
    const expected =
      '<div class="marker-title">123</div>' +
      '<h4>Operating Hours</h4>' +
      '<span>0</span>' +
      '<h4>Address</h4>' +
      '<span>false</span>';
    const result = formatHTMLforMarker(props);
    expect(result).toBe(expected);
  });

  it('should insert "undefined" when some properties are missing', () => {
    const props = {
      name: 'Only Name',
    };
    const expected =
      '<div class="marker-title">Only Name</div>' +
      '<h4>Operating Hours</h4>' +
      '<span>undefined</span>' +
      '<h4>Address</h4>' +
      '<span>undefined</span>';
    const result = formatHTMLforMarker(props);
    expect(result).toBe(expected);
  });

  it('should throw a TypeError when called with null', () => {
    expect(() => formatHTMLforMarker(null)).toThrow(TypeError);
  });

  it('should throw a TypeError when called with undefined', () => {
    expect(() => formatHTMLforMarker(undefined)).toThrow(TypeError);
  });
});
