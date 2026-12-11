import '@testing-library/jest-dom';

if (typeof global.MessageChannel === 'undefined') {
  const { MessageChannel } = require('worker_threads');
  global.MessageChannel = MessageChannel;
}

jest.mock(
  '@rc-component/picker/locale/en_US',
  () => ({ __esModule: true, default: {} }),
  { virtual: true },
);

jest.mock(
  '@rc-component/picker/generate/dayjs',
  () => ({ __esModule: true, default: {} }),
  { virtual: true },
);

if (typeof window !== 'undefined' && !window.matchMedia) {
  Object.defineProperty(window, 'matchMedia', {
    writable: true,
    value: (query) => ({
      matches: false,
      media: query,
      onchange: null,
      addListener: () => {},
      removeListener: () => {},
      addEventListener: () => {},
      removeEventListener: () => {},
      dispatchEvent: () => false,
    }),
  });
}

if (typeof window !== 'undefined' && !window.ResizeObserver) {
  window.ResizeObserver = class ResizeObserver {
    observe() {}
    unobserve() {}
    disconnect() {}
  };
}
