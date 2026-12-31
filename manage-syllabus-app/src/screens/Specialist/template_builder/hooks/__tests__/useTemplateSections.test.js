import { renderHook, act } from '@testing-library/react';
import { message } from 'antd';
import useTemplateSections from '../useTemplateSections';

describe('useTemplateSections', () => {
  beforeEach(() => {
    jest.spyOn(message, 'success').mockImplementation(() => {});
  });

  afterEach(() => {
    jest.restoreAllMocks();
  });

  const initialSections = [
    {
      id: 'sec-1',
      name: 'Thông tin chung',
      position: 1,
      sub_sections: [
        { id: 'sub-1', name: 'Tên môn', position: 1 },
        { id: 'sub-2', name: 'Số tín chỉ', position: 2 },
      ],
    },
    {
      id: 'sec-2',
      name: 'Mục tiêu',
      position: 2,
      sub_sections: [],
    },
  ];

  test('handleDragEnd reorders main sections and renumbers positions', () => {
    const setSections = jest.fn();
    const onMarkDirty = jest.fn();
    const { result } = renderHook(() =>
      useTemplateSections(initialSections, setSections, { name: 'Tpl' }, jest.fn(), onMarkDirty),
    );

    act(() => {
      result.current.handleDragEnd({ active: { id: 'sec-1' }, over: { id: 'sec-2' } });
    });
    expect(setSections.mock.calls[0][0].map((s) => `${s.id}:${s.position}`)).toEqual(['sec-2:1', 'sec-1:2']);
    expect(onMarkDirty).toHaveBeenCalledTimes(1);
  });

  test('handleDragEnd reorders sub sections and renumbers positions', () => {
    const setSections = jest.fn();
    const onMarkDirty = jest.fn();
    const { result } = renderHook(() =>
      useTemplateSections(initialSections, setSections, { name: 'Tpl' }, jest.fn(), onMarkDirty),
    );

    act(() => {
      result.current.handleDragEnd({ active: { id: 'sub-1' }, over: { id: 'sub-2' } });
    });
    const subs = setSections.mock.calls[0][0][0].sub_sections;
    expect(subs.map((s) => `${s.id}:${s.position}`)).toEqual(['sub-2:1', 'sub-1:2']);
    expect(onMarkDirty).toHaveBeenCalledTimes(1);
  });

  test('handleDragEnd ignores null over or same active/over id', () => {
    const setSections = jest.fn();
    const onMarkDirty = jest.fn();
    const { result } = renderHook(() =>
      useTemplateSections(initialSections, setSections, { name: 'Tpl' }, jest.fn(), onMarkDirty),
    );

    act(() => {
      result.current.handleDragEnd({ active: { id: 'sec-1' }, over: null });
      result.current.handleDragEnd({ active: { id: 'sec-1' }, over: { id: 'sec-1' } });
    });
    expect(setSections).not.toHaveBeenCalled();
    expect(onMarkDirty).not.toHaveBeenCalled();
  });

  test('handleAddMainSection appends new section and marks dirty', () => {
    const setSections = jest.fn();
    const onMarkDirty = jest.fn();
    const { result } = renderHook(() =>
      useTemplateSections(initialSections, setSections, { name: 'Tpl' }, jest.fn(), onMarkDirty),
    );

    act(() => {
      result.current.handleAddMainSection({ id: 'sec-3', name: 'Đánh giá', position: 3 });
    });
    expect(setSections.mock.calls[0][0]).toHaveLength(3);
    expect(onMarkDirty).toHaveBeenCalledTimes(1);
  });

  test('handleRemoveMainSection removes target and renumbers remaining', () => {
    const setSections = jest.fn();
    const onMarkDirty = jest.fn();
    const { result } = renderHook(() =>
      useTemplateSections(initialSections, setSections, { name: 'Tpl' }, jest.fn(), onMarkDirty),
    );

    act(() => {
      result.current.handleRemoveMainSection('sec-1');
    });
    expect(setSections.mock.calls[0][0]).toEqual([
      expect.objectContaining({ id: 'sec-2', position: 1 }),
    ]);
    expect(onMarkDirty).toHaveBeenCalledTimes(1);
  });

  test('handleUpdateSectionName and handleUpdateSubName skip unchanged names', () => {
    const setSections = jest.fn();
    const onMarkDirty = jest.fn();
    const { result } = renderHook(() =>
      useTemplateSections(initialSections, setSections, { name: 'Tpl' }, jest.fn(), onMarkDirty),
    );

    act(() => {
      result.current.handleUpdateSectionName('sec-1', 'Thông tin chung');
      result.current.handleUpdateSubName('sec-1', 'sub-1', 'Tên môn');
    });
    expect(setSections).not.toHaveBeenCalled();

    act(() => {
      result.current.handleUpdateSectionName('sec-1', 'Tên mới');
      result.current.handleUpdateSubName('sec-1', 'sub-1', 'Tên con mới');
    });
    expect(setSections).toHaveBeenCalledTimes(2);
    expect(onMarkDirty).toHaveBeenCalledTimes(2);
  });

  test('handleAddSubSection and handleRemoveSubSection update sub_sections', () => {
    const setSections = jest.fn();
    const onMarkDirty = jest.fn();
    const { result } = renderHook(() =>
      useTemplateSections(initialSections, setSections, { name: 'Tpl' }, jest.fn(), onMarkDirty),
    );

    act(() => {
      result.current.handleAddSubSection('sec-2', { id: 'sub-3', name: 'CLO', position: 1 });
      result.current.handleRemoveSubSection('sec-1', 'sub-1');
    });
    expect(setSections.mock.calls[0][0][1].sub_sections).toHaveLength(1);
    expect(setSections.mock.calls[1][0][0].sub_sections).toEqual([
      expect.objectContaining({ id: 'sub-2', position: 1 }),
    ]);
    expect(onMarkDirty).toHaveBeenCalledTimes(2);
  });

  test('handleUpdateTemplateName updates meta only when name changes', () => {
    const setMeta = jest.fn();
    const onMarkDirty = jest.fn();
    const { result } = renderHook(() =>
      useTemplateSections(initialSections, jest.fn(), { name: 'Tpl 1' }, setMeta, onMarkDirty),
    );

    act(() => {
      result.current.handleUpdateTemplateName('Tpl 1');
    });
    expect(setMeta).not.toHaveBeenCalled();

    act(() => {
      result.current.handleUpdateTemplateName('Tpl 2');
    });
    expect(setMeta).toHaveBeenCalledWith({ name: 'Tpl 2' });
    expect(onMarkDirty).toHaveBeenCalledTimes(1);
  });

  test('blocks removing protected system sub_section and main_section containing it', () => {
    const setSections = jest.fn();
    const onMarkDirty = jest.fn();
    const sectionsWithProtected = [
      {
        id: 'sec-ref',
        name: 'Hệ thống',
        position: 1,
        sub_sections: [
          { id: 'sub-name', code: 'subject_name_vi', name: 'Tên môn học', type: 'text', position: 1 },
          { id: 'sub-code', code: 'subject_code', name: 'Mã môn học', type: 'text', position: 2 },
        ],
      },
    ];
    const { result } = renderHook(() =>
      useTemplateSections(sectionsWithProtected, setSections, { name: 'Tpl' }, jest.fn(), onMarkDirty),
    );

    act(() => {
      result.current.handleRemoveSubSection('sec-ref', 'sub-name');
      result.current.handleRemoveSubSection('sec-ref', 'sub-code');
      result.current.handleRemoveMainSection('sec-ref');
    });
    expect(setSections).not.toHaveBeenCalled();
    expect(onMarkDirty).not.toHaveBeenCalled();
  });
});
