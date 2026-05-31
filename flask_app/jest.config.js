module.exports = {
  testEnvironment: 'jsdom',
  transform: { '^.+\\.[jt]sx?$': '/usr/local/lib/node_modules/babel-jest' },
  transformIgnorePatterns: ['/node_modules/'],
  collectCoverageFrom: ['static/src/**/*.{js,jsx}'],
  coverageProvider: 'v8',
};
