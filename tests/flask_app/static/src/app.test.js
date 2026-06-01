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
  it('should return correctly formatted HTML when all properties are provided', () => {
    const props = {
      name: 'Food Truck',
      hours: '9am - 5pm',
      address: '123 Main St',
    };
    const result = formatHTMLforMarker(props);
    const expected =
      '<div class="marker-title">Food Truck</div>' +
      '<h4>Operating Hours</h4>' +
      '<span>9am - 5pm</span>' +
      '<h4>Address</h4>' +
      '<span>123 Main St</span>';
    expect(result).toBe(expected);
  });

  it('should embed empty strings correctly when properties are empty', () => {
    const props = {
      name: '',
      hours: '',
      address: '',
    };
    const result = formatHTMLforMarker(props);
    expect(result).toContain('<div class="marker-title"></div>');
    expect(result).toContain('<span></span><h4>Address</h4><span></span>');
  });

  it('should convert undefined property values to the string "undefined"', () => {
    const props = {
      name: undefined,
      hours: undefined,
      address: undefined,
    };
    const result = formatHTMLforMarker(props);
    expect(result).toContain('<div class="marker-title">undefined</div>');
    expect(result).toContain('<span>undefined</span>');
  });

  it('should handle non‑string values by coercing them to strings', () => {
    const props = {
      name: 123,
      hours: true,
      address: null,
    };
    const result = formatHTMLforMarker(props);
    expect(result).toContain('<div class="marker-title">123</div>');
    expect(result).toContain('<span>true</span>');
    expect(result).toContain('<span>null</span>');
  });

  it('should throw a TypeError when called with null', () => {
    expect(() => formatHTMLforMarker(null)).toThrow(TypeError);
  });

  it('should throw a TypeError when called with undefined', () => {
    expect(() => formatHTMLforMarker(undefined)).toThrow(TypeError);
  });
});
