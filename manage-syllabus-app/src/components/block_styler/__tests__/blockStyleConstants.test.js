import {
  splitCreditCustomColumns,
  classifyScheduleActivity,
  buildScheduleDefaultColumns,
  buildScheduleDefaultWidthFormula,
  getDefaultWidthFormula,
} from '../config/blockStyleConstants';

describe('block_styler constants helpers', () => {
  test('splitCreditCustomColumns keeps single column in gridCols', () => {
    const single = [{ key: 'c1', column_type: 'text' }];
    expect(splitCreditCustomColumns(single)).toEqual({ gridCols: single, hybridCols: [] });
  });

  test('splitCreditCustomColumns splits numeric to gridCols and text to hybridCols when >= 2', () => {
    const mixed = [
      { key: 'c1', column_type: 'int' },
      { key: 'c2', column_type: 'text' },
      { key: 'c3', column_type: 'text' },
    ];
    const res = splitCreditCustomColumns(mixed);
    expect(res.gridCols.map((c) => c.key)).toEqual(['c1']);
    expect(res.hybridCols.map((c) => c.key)).toEqual(['c2', 'c3']);
  });

  test('classifyScheduleActivity detects self_study, online, offline, and unknown', () => {
    expect(classifyScheduleActivity('Tự học')).toBe('self_study');
    expect(classifyScheduleActivity('Trực tuyến')).toBe('online');
    expect(classifyScheduleActivity('Trên lớp')).toBe('offline');
    expect(classifyScheduleActivity('Khác')).toBe('');
  });

  test('buildScheduleDefaultColumns builds 5 + 2*N columns for custom activities', () => {
    const cols = buildScheduleDefaultColumns([
      { id: 1, name: 'Tự học' },
      { id: 2, name: 'Trên lớp' },
      { id: 3, name: 'Trực tuyến' },
      { id: 9, name: 'Thực hành lab' },
    ]);
    expect(cols).toHaveLength(13);
    expect(cols.map((c) => c.key)).toContain('col_act_9');
    expect(cols.map((c) => c.key)).toContain('col_hrs_9');
  });

  test('should match column count when building schedule width formula for 3 and 4 activities', () => {
    const defaultFormulaTokens = buildScheduleDefaultWidthFormula(null).split(/\s+/);
    const customFormulaTokens = buildScheduleDefaultWidthFormula([
      { id: 1, name: 'Offline' },
      { id: 2, name: 'Online' },
      { id: 3, name: 'Self-study' },
      { id: 4, name: 'Lab' },
    ]).split(/\s+/);
    expect(defaultFormulaTokens).toHaveLength(11);
    expect(customFormulaTokens).toHaveLength(13);
  });

  test('getDefaultWidthFormula handles credit, extra, truncated, unknown, and zero columns', () => {
    expect(getDefaultWidthFormula('credit', 0)).toBe('');
    expect(getDefaultWidthFormula('credit', 4)).toBe('3 3 3 3');
    expect(getDefaultWidthFormula('credit', 5)).toBe('3 3 3 3 1');
    expect(getDefaultWidthFormula('credit', 2)).toBe('3 3');
    expect(getDefaultWidthFormula('unknown_table', 3)).toBe('4 4 4');
  });
});
