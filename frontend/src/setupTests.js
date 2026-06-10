const originalConsoleError = console.error;

beforeAll(() => {
  jest.spyOn(console, 'error').mockImplementation((...args) => {
    const message = args[0];
    if (typeof message === 'string' && message.includes('ReactDOMTestUtils.act is deprecated')) {
      return;
    }
    originalConsoleError(...args);
  });
});

afterAll(() => {
  if (console.error.mockRestore) {
    console.error.mockRestore();
  }
});
