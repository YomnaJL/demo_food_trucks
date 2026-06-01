import React from 'react';
    import { render, screen, fireEvent, waitFor, act } from '@testing-library/react';
import '@testing-library/jest-dom';
import Sidebar from '../../../../../flask_app/static/src/components/Sidebar';

jest.mock('superagent', () => ({
  get: jest.fn().mockReturnValue({
    set:   jest.fn().mockReturnThis(),
    query: jest.fn().mockReturnThis(),
    send:  jest.fn().mockReturnThis(),
    end:   jest.fn().mockImplementation((cb) => cb(null, { body: {} })),
  }),
  post: jest.fn().mockReturnValue({
    send:  jest.fn().mockReturnThis(),
    end:   jest.fn().mockImplementation((cb) => cb(null, { body: {} })),
  }),
}));
jest.mock('../../../../../flask_app/static/src/components/Intro', () => () => null);
jest.mock('../../../../../flask_app/static/src/components/Vendor', () => () => null);

// React class component — do NOT inline methods.
// Access methods via: const ref = React.createRef(); render(<Component ref={ref} />); ref.current.method();

describe('Sidebar.plotOnMap', () => {
  let mockMap;
  let ref;

  const createResults = () => ({
    trucks: [
      {
        name: 'VendorA',
        branches: [
          {
            location: { longitude: '-122.0', latitude: '37.0' },
            schedule: '9-5',
            hours: '9-5',
            address: 'Addr A',
          },
          {
            location: { longitude: '-123.0', latitude: '38.0' },
            schedule: '10-6',
            hours: '10-6',
            address: 'Addr B',
          },
        ],
      },
      {
        name: 'VendorB',
        branches: [
          {
            location: { longitude: '-124.0', latitude: '39.0' },
            schedule: '11-7',
            hours: '11-7',
            address: 'Addr C',
          },
        ],
      },
    ],
  });

  beforeEach(() => {
    jest.clearAllMocks();

    mockMap = {
      getLayer: jest.fn().mockReturnValue(true),
      getSource: jest.fn().mockReturnValue(true),
      removeLayer: jest.fn(),
      removeSource: jest.fn(),
      addSource: jest.fn().mockReturnThis(),
      addLayer: jest.fn().mockReturnThis(),
    };

    ref = React.createRef();
    render(<Sidebar ref={ref} map={mockMap} />);
  });

  it('adds both usual and highlight layers when a matching vendor is provided', async () => {
    act(() => {
      ref.current.setState({ results: createResults(), firstLoad: false });
    });

    act(() => {
      ref.current.plotOnMap('VendorA');
    });

    // clearing existing layers
    expect(mockMap.getLayer).toHaveBeenCalledWith('trucks');
    expect(mockMap.getLayer).toHaveBeenCalledWith('trucks-highlight');
    expect(mockMap.removeLayer).toHaveBeenCalledTimes(2);
    expect(mockMap.removeSource).toHaveBeenCalledTimes(2);

    // usual layer source
    const trucksSourceCall = mockMap.addSource.mock.calls.find(c => c[0] === 'trucks');
    expect(trucksSourceCall).toBeDefined();
    const usualFeatures = trucksSourceCall[1].data.features;
    expect(usualFeatures).toHaveLength(1);
    expect(usualFeatures[0].properties.name).toBe('VendorB');
    expect(usualFeatures[0].geometry.coordinates).toEqual([-124, 39]);

    // highlight layer source
    const highlightSourceCall = mockMap.addSource.mock.calls.find(c => c[0] === 'trucks-highlight');
    expect(highlightSourceCall).toBeDefined();
    const highlightFeatures = highlightSourceCall[1].data.features;
    expect(highlightFeatures).toHaveLength(2);
    highlightFeatures.forEach(f => {
      expect(f.properties.name).toBe('VendorA');
    });
  });

  it('adds only the usual layer when no vendor argument is supplied', async () => {
    act(() => {
      ref.current.setState({ results: createResults(), firstLoad: false });
    });

    act(() => {
      ref.current.plotOnMap(); // no vendor
    });

    // only the normal source/layer should be added
    const trucksSourceCall = mockMap.addSource.mock.calls.find(c => c[0] === 'trucks');
    expect(trucksSourceCall).toBeDefined();
    const allFeatures = trucksSourceCall[1].data.features;
    expect(allFeatures).toHaveLength(3); // all markers from both vendors

    const highlightSourceCall = mockMap.addSource.mock.calls.find(c => c[0] === 'trucks-highlight');
    expect(highlightSourceCall).toBeUndefined();
  });

  it('adds a highlight layer with zero features when vendor does not match any result', async () => {
    act(() => {
      ref.current.setState({ results: createResults(), firstLoad: false });
    });

    act(() => {
      ref.current.plotOnMap('NonexistentVendor');
    });

    // highlight layer should still be added (empty GeoJSON)
    const highlightSourceCall = mockMap.addSource.mock.calls.find(c => c[0] === 'trucks-highlight');
    expect(highlightSourceCall).toBeDefined();
    const highlightFeatures = highlightSourceCall[1].data.features;
    expect(highlightFeatures).toHaveLength(0);

    // usual layer should contain all markers
    const trucksSourceCall = mockMap.addSource.mock.calls.find(c => c[0] === 'trucks');
    expect(trucksSourceCall).toBeDefined();
    expect(trucksSourceCall[1].data.features).toHaveLength(3);
  });
});

describe('Sidebar.handleSearch', () => {
  let mockMap;

  beforeEach(() => {
    jest.clearAllMocks();
    mockMap = {
      getLayer: jest.fn().mockReturnValue(false),
      getSource: jest.fn().mockReturnValue(false),
      removeLayer: jest.fn(),
      removeSource: jest.fn(),
      addSource: jest.fn().mockReturnThis(),
      addLayer: jest.fn().mockReturnThis(),
    };
  });

  it('prevents default event and calls fetchResults when invoked directly', () => {
    const ref = React.createRef();
    render(<Sidebar ref={ref} map={mockMap} />);

    const fetchSpy = jest
      .spyOn(ref.current, 'fetchResults')
      .mockImplementation(() => {});

    const mockEvent = { preventDefault: jest.fn() };

    act(() => {
      ref.current.handleSearch(mockEvent);
    });

    expect(mockEvent.preventDefault).toHaveBeenCalledTimes(1);
    expect(fetchSpy).toHaveBeenCalledTimes(1);
  });

  it('calls fetchResults on form submission via the UI', async () => {
    const ref = React.createRef();
    render(<Sidebar ref={ref} map={mockMap} />);

    const fetchSpy = jest
      .spyOn(ref.current, 'fetchResults')
      .mockImplementation(() => {});

    // locate the form element
    const input = screen.getByPlaceholderText(
      /Burgers, Tacos or Wraps\?/i
    );
    const form = input.closest('form');

    // submit the form
    fireEvent.submit(form);

    // fetchResults should be called once as a result of the submit handler
    expect(fetchSpy).toHaveBeenCalledTimes(1);
  });
});

describe('Sidebar.onChange', () => {
  let mockMap;

  beforeEach(() => {
    mockMap = {
      getLayer: jest.fn(),
      removeLayer: jest.fn(),
      getSource: jest.fn(),
      removeSource: jest.fn(),
      addSource: jest.fn().mockReturnThis(),
      addLayer: jest.fn().mockReturnThis(),
    };
  });

  it('updates the input value when user types', async () => {
    render(<Sidebar map={mockMap} />);

    const input = screen.getByPlaceholderText(/Burgers, Tacos or Wraps\?/i);
    expect(input).toHaveValue('');

    fireEvent.change(input, { target: { value: 'pizza' } });

    const updated = await screen.findByDisplayValue('pizza');
    expect(updated).toBeInTheDocument();
  });

  it('handles multiple sequential changes correctly', async () => {
    render(<Sidebar map={mockMap} />);

    const input = screen.getByPlaceholderText(/Burgers, Tacos or Wraps\?/i);

    fireEvent.change(input, { target: { value: 'taco' } });
    await screen.findByDisplayValue('taco');

    fireEvent.change(input, { target: { value: 'burger' } });
    const final = await screen.findByDisplayValue('burger');
    expect(final).toBeInTheDocument();
  });
});

describe('Sidebar.handleHover', () => {
  let mockMap;
  let ref;

  const sampleResults = {
    trucks: [
      {
        name: 'VendorA',
        branches: [
          {
            location: { longitude: '10', latitude: '20' },
            schedule: {},
            hours: '9-5',
            address: '123 Main St',
          },
        ],
      },
      {
        name: 'VendorB',
        branches: [
          {
            location: { longitude: '30', latitude: '40' },
            schedule: {},
            hours: '10-6',
            address: '456 Side Rd',
          },
        ],
      },
    ],
  };

  beforeEach(() => {
    jest.clearAllMocks();

    mockMap = {
      getLayer: jest.fn().mockReturnValue(false),
      getSource: jest.fn().mockReturnValue(false),
      removeLayer: jest.fn(),
      removeSource: jest.fn(),
      addSource: jest.fn().mockImplementation(function () {
        return this;
      }),
      addLayer: jest.fn().mockImplementation(function () {
        return this;
      }),
    };

    ref = React.createRef();
    render(<Sidebar ref={ref} map={mockMap} />);
    // set component to a non‑first‑load state with sample results
    act(() => {
      ref.current.setState({ results: sampleResults, firstLoad: false });
    });
  });

  it('calls plotOnMap with a vendor name and adds highlight layer', () => {
    act(() => {
      ref.current.handleHover('VendorA');
    });

    // both the regular and highlight sources should be added
    expect(mockMap.addSource).toHaveBeenCalledTimes(2);
    expect(mockMap.addSource).toHaveBeenCalledWith(
      'trucks',
      expect.objectContaining({ type: 'geojson' })
    );
    expect(mockMap.addSource).toHaveBeenCalledWith(
      'trucks-highlight',
      expect.objectContaining({ type: 'geojson' })
    );

    // each source is followed by a layer addition
    expect(mockMap.addLayer).toHaveBeenCalledTimes(2);
    expect(mockMap.addLayer).toHaveBeenCalledWith(
      expect.objectContaining({ id: 'trucks' })
    );
    expect(mockMap.addLayer).toHaveBeenCalledWith(
      expect.objectContaining({ id: 'trucks-highlight' })
    );
  });

  it('calls plotOnMap without a vendor name and does not add highlight layer', () => {
    act(() => {
      ref.current.handleHover(undefined);
    });

    // only the regular source should be added
    expect(mockMap.addSource).toHaveBeenCalledTimes(1);
    expect(mockMap.addSource).toHaveBeenCalledWith(
      'trucks',
      expect.objectContaining({ type: 'geojson' })
    );
    expect(mockMap.addSource).not.toHaveBeenCalledWith(
      'trucks-highlight',
      expect.anything()
    );

    // only one layer should be added
    expect(mockMap.addLayer).toHaveBeenCalledTimes(1);
    expect(mockMap.addLayer).toHaveBeenCalledWith(
      expect.objectContaining({ id: 'trucks' })
    );
  });
});
