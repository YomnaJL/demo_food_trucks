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
