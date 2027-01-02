import { renderHook, act } from '@testing-library/react';
import { message } from 'antd';
import { useBlockDrawerHistory, areObjectsEqual } from '../hooks/useBlockDrawerHistory';

describe('areObjectsEqual', () => {
  test('ignores undefined, null, and empty string values', () => {
    expect(
      areObjectsEqual({ bold: true, color: undefined }, { bold: true, italic: null, font: '' }),
    ).toBe(true);
  });

  test('returns false when boolean values differ', () => {
    expect(areObjectsEqual({ bold: true }, { bold: false })).toBe(false);
  });

  test('handles null and undefined objects safely', () => {
    expect(areObjectsEqual(null, undefined)).toBe(true);
    expect(areObjectsEqual({}, null)).toBe(false);
  });

  test('returns false when cleaned key counts differ', () => {
    expect(areObjectsEqual({ x: 1, y: 2 }, { x: 1 })).toBe(false);
  });
});

describe('useBlockDrawerHistory', () => {
  beforeEach(() => {
    jest.useFakeTimers();
    jest.spyOn(message, 'info').mockImplementation(() => {});
  });

  afterEach(() => {
    jest.clearAllTimers();
    jest.useRealTimers();
    jest.restoreAllMocks();
  });

  const baseBlock = {
    id: 101,
    code: 'CREDIT',
    style_config: { title_style: { bold: true }, content_style: { font_size_pt: 12 } },
    config: { table_code: 'credit', display_type: 'TABLE', text_format: 'INLINE' },
  };

  test('initializes titleStyle, contentStyle, labels and isDirty=false', () => {
    const { result } = renderHook(() =>
      useBlockDrawerHistory({
        block: baseBlock,
        blockLayout: { label_overrides: { credit: { credit_total: 'Tổng TC' } } },
        customColumns: [{ id: 1, table_code: 'credit', label: 'Ghi chú' }],
        isOpen: true,
        tableCode: 'credit',
        isDisplayTypeSupported: true,
      }),
    );

    expect(result.current.titleStyle.bold).toBe(true);
    expect(result.current.contentStyle.font_size_pt).toBe(12);
    expect(result.current.tableLabelOverrides).toEqual({ credit_total: 'Tổng TC' });
    expect(result.current.draftCustomColumns).toHaveLength(1);
    expect(result.current.isDirty).toBe(false);
  });

  test('marks isDirty=true after modifying titleStyle', () => {
    const { result } = renderHook(() =>
      useBlockDrawerHistory({
        block: baseBlock,
        blockLayout: {},
        customColumns: [],
        isOpen: true,
        tableCode: 'credit',
        isDisplayTypeSupported: true,
      }),
    );

    act(() => {
      result.current.setTitleStyle({ bold: false });
    });
    expect(result.current.isDirty).toBe(true);
  });

  test('regression — new customColumns reference while open preserves user edits', () => {
    const { result, rerender } = renderHook((props) => useBlockDrawerHistory(props), {
      initialProps: {
        block: baseBlock,
        blockLayout: {},
        customColumns: [],
        isOpen: true,
        tableCode: 'credit',
        isDisplayTypeSupported: true,
      },
    });

    act(() => {
      result.current.setTitleStyle({ bold: true, color: '#FF0000' });
    });

    rerender({
      block: baseBlock,
      blockLayout: {},
      customColumns: [],
      isOpen: true,
      tableCode: 'credit',
      isDisplayTypeSupported: true,
    });

    expect(result.current.titleStyle.color).toBe('#FF0000');
    expect(result.current.isDirty).toBe(true);
  });

  test('closing and reopening with another block resets state cleanly', () => {
    const block2 = {
      id: 202,
      code: 'DESC',
      style_config: { title_style: { italic: true }, content_style: { font_size_pt: 14 } },
      config: { display_type: 'TABLE' },
    };
    const { result, rerender } = renderHook((props) => useBlockDrawerHistory(props), {
      initialProps: {
        block: baseBlock,
        blockLayout: {},
        customColumns: [],
        isOpen: true,
        tableCode: 'credit',
        isDisplayTypeSupported: true,
      },
    });

    act(() => {
      result.current.setTitleStyle({ bold: false });
    });
    expect(result.current.isDirty).toBe(true);

    rerender({
      block: baseBlock,
      blockLayout: {},
      customColumns: [],
      isOpen: false,
      tableCode: 'credit',
      isDisplayTypeSupported: true,
    });
    rerender({
      block: block2,
      blockLayout: {},
      customColumns: [],
      isOpen: true,
      tableCode: 'desc',
      isDisplayTypeSupported: false,
    });

    expect(result.current.titleStyle).toEqual({ italic: true });
    expect(result.current.contentStyle).toEqual({ font_size_pt: 14 });
    expect(result.current.isDirty).toBe(false);
  });

  test('handleUndo reverts debounced titleStyle snapshot and sets canRedo', () => {
    const { result } = renderHook(() =>
      useBlockDrawerHistory({
        block: baseBlock,
        blockLayout: {},
        customColumns: [],
        isOpen: true,
        tableCode: 'credit',
        isDisplayTypeSupported: true,
      }),
    );

    act(() => {
      result.current.setTitleStyle({ bold: false });
    });
    act(() => {
      jest.advanceTimersByTime(400);
    });
    expect(result.current.canUndo).toBe(true);

    act(() => {
      result.current.handleUndo();
    });
    act(() => {
      jest.advanceTimersByTime(100);
    });

    expect(result.current.titleStyle).toEqual({ bold: true });
    expect(result.current.canRedo).toBe(true);
    expect(message.info).not.toHaveBeenCalled();
  });

  test('handleRedo restores undone titleStyle snapshot', () => {
    const { result } = renderHook(() =>
      useBlockDrawerHistory({
        block: baseBlock,
        blockLayout: {},
        customColumns: [],
        isOpen: true,
        tableCode: 'credit',
        isDisplayTypeSupported: true,
      }),
    );

    act(() => {
      result.current.setTitleStyle({ bold: false });
    });
    act(() => {
      jest.advanceTimersByTime(400);
    });
    act(() => {
      result.current.handleUndo();
    });
    act(() => {
      jest.advanceTimersByTime(100);
    });
    act(() => {
      result.current.handleRedo();
    });
    act(() => {
      jest.advanceTimersByTime(100);
    });

    expect(result.current.titleStyle).toEqual({ bold: false });
    expect(message.info).not.toHaveBeenCalled();
  });

  test('Ctrl+Z and Ctrl+Y only trigger when drawer isOpen=true', () => {
    const { result, rerender } = renderHook((props) => useBlockDrawerHistory(props), {
      initialProps: {
        block: baseBlock,
        blockLayout: {},
        customColumns: [],
        isOpen: true,
        tableCode: 'credit',
        isDisplayTypeSupported: true,
      },
    });

    act(() => {
      result.current.setDisplayType('TEXT');
    });
    act(() => {
      jest.advanceTimersByTime(400);
    });
    act(() => {
      window.dispatchEvent(new KeyboardEvent('keydown', { key: 'z', ctrlKey: true }));
    });
    act(() => {
      jest.advanceTimersByTime(100);
    });
    expect(result.current.displayType).toBe('TABLE');

    rerender({
      block: baseBlock,
      blockLayout: {},
      customColumns: [],
      isOpen: false,
      tableCode: 'credit',
      isDisplayTypeSupported: true,
    });
    act(() => {
      window.dispatchEvent(new KeyboardEvent('keydown', { key: 'y', ctrlKey: true }));
    });
    expect(result.current.displayType).toBe('TABLE');
  });

  test('normalizes legacy TABLE and lowercase display_type on selection blocks without marking dirty', () => {
    const legacySelection = {
      id: 301,
      code: 'language',
      block_type: 'selection',
      style_config: {},
      config: { code: 'language', display_type: 'TABLE' },
    };
    const { result, rerender } = renderHook((props) => useBlockDrawerHistory(props), {
      initialProps: {
        block: legacySelection,
        blockLayout: {},
        customColumns: [],
        isOpen: true,
        tableCode: 'language',
        isDisplayTypeSupported: true,
      },
    });
    expect(result.current.displayType).toBe('INLINE_TEXT');
    expect(result.current.isDirty).toBe(false);

    const checkboxSelection = {
      id: 302,
      code: 'knowledge_components',
      block_type: 'selection',
      style_config: {},
      config: { code: 'knowledge_components', display_type: 'checkbox_grid_2col' },
    };
    rerender({
      block: checkboxSelection,
      blockLayout: {},
      customColumns: [],
      isOpen: true,
      tableCode: 'knowledge_components',
      isDisplayTypeSupported: true,
    });
    expect(result.current.displayType).toBe('CHECKBOX_GRID_2COL');
    expect(result.current.isDirty).toBe(false);
  });
});
