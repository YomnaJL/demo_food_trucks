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

describe('Sidebar.onChange', () => {
  let mockMap;

  beforeEach(() => {
    jest.clearAllMocks();
    mockMap = {
      getLayer: jest.fn(),
      removeLayer: jest.fn(),
      getSource: jest.fn(),
      removeSource: jest.fn(),
      addSource: jest.fn().mockReturnThis(),
      addLayer: jest.fn().mockReturnThis(),
    };
  });

  it('updates the input value when the user types', () => {
    render(<Sidebar map={mockMap} />);
    const input = screen.getByPlaceholderText(
      /Burgers, Tacos or Wraps\?/i
    );
    fireEvent.change(input, { target: { value: 'pizza' } });
    expect(input).toHaveValue('pizza');
  });

  it('updates the input value when onChange is invoked programmatically via ref', () => {
    const ref = React.createRef();
    render(<Sidebar ref={ref} map={mockMap} />);
    act(() => {
      ref.current.onChange({ target: { value: 'sushi' } });
    });
    const input = screen.getByPlaceholderText(
      /Burgers, Tacos or Wraps\?/i
    );
    expect(input).toHaveValue('sushi');
  });
});

describe('Sidebar.handleHover', () => {
  const { render, act } = require('@testing-library/react');
  const React = require('react');

  let mockMap;

  beforeEach(() => {
    jest.clearAllMocks();
    // mock map object with the methods plotOnMap expects
    mockMap = {
      getLayer: jest.fn(),
      removeLayer: jest.fn(),
      getSource: jest.fn(),
      removeSource: jest.fn(),
      addSource: jest.fn().mockReturnThis(),
      addLayer: jest.fn().mockReturnThis(),
    };
  });

  it('delegates to plotOnMap with the provided vendor name', () => {
    const ref = React.createRef();
    render(<Sidebar ref={ref} map={mockMap} />);
    const plotSpy = jest
      .spyOn(ref.current, 'plotOnMap')
      .mockImplementation(() => {});
    act(() => {
      ref.current.handleHover('TacoTruck');
    });
    expect(plotSpy).toHaveBeenCalledTimes(1);
    expect(plotSpy).toHaveBeenCalledWith('TacoTruck');
  });

  it('delegates to plotOnMap when called without a vendor name', () => {
    const ref = React.createRef();
    render(<Sidebar ref={ref} map={mockMap} />);
    const plotSpy = jest
      .spyOn(ref.current, 'plotOnMap')
      .mockImplementation(() => {});
    act(() => {
      ref.current.handleHover(undefined);
    });
    expect(plotSpy).toHaveBeenCalledTimes(1);
    expect(plotSpy).toHaveBeenCalledWith(undefined);
  });
});
