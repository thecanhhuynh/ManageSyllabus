import { endpoints } from './config/Apis';

describe('Apis configuration', () => {
  test('exposes core template and syllabus endpoints', () => {
    expect(endpoints['template-style-config'](12)).toContain('/templates/12/');
    expect(endpoints['template-blocks'](12)).toContain('/templates/12/');
    expect(endpoints['template-custom-columns'](12)).toContain('/templates/12/');
    expect(endpoints['template-header-footer'](12)).toContain('/templates/12/');
  });
});
