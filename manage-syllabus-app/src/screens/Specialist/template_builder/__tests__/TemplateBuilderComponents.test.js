import React from 'react';
import { render, screen, fireEvent } from '@testing-library/react';
import { Form } from 'antd';
import TemplateStudioHeader from '../TemplateStudioHeader';
import SortableSubSectionRow from '../SortableSubSectionRow';
import TextEditor from '../../../../plugins/Text/TextEditor';
import { useSyllabusStore } from '../../../../store/useSyllabusStore';

jest.mock('@dnd-kit/sortable', () => ({
  useSortable: () => ({
    attributes: {},
    listeners: {},
    setNodeRef: jest.fn(),
    transform: null,
    transition: null,
    isDragging: false,
  }),
}));

describe('TemplateStudioHeader & SyncStatusTag', () => {
  const baseProps = {
    templateName: 'Mẫu 2025',
    version: '1.0',
    onBack: jest.fn(),
    onReload: jest.fn(),
    onSaveManual: jest.fn(),
    onUpdateTemplateName: jest.fn(),
    onOpenAddMainModal: jest.fn(),
    onOpenHeaderFooterModal: jest.fn(),
    onOpenBulkSpacingModal: jest.fn(),
    onRollbackBulkSpacing: jest.fn(),
    onOpenDocxPreview: jest.fn(),
    onPublish: jest.fn(),
  };

  test('published & synced state shows Đã ban hành, hides Ban hành, disables Save/Rollback', () => {
    render(
      <TemplateStudioHeader
        {...baseProps}
        isPublished
        syncStatus="synced"
        hasUnsavedChanges={false}
        canRollback={false}
      />,
    );
    expect(screen.getByText('Đã ban hành')).toBeInTheDocument();
    expect(screen.getByText('Đã lưu')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /Ban hành/i })).not.toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Lưu thay đổi/i })).toBeDisabled();
  });

  test('draft & unsaved state shows Bản nháp, enables Save and shows Ban hành', () => {
    render(
      <TemplateStudioHeader
        {...baseProps}
        isPublished={false}
        syncStatus="unsaved"
        hasUnsavedChanges
        canRollback
      />,
    );
    expect(screen.getByText('Bản nháp')).toBeInTheDocument();
    expect(screen.getByText('Chưa lưu thay đổi')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Ban hành/i })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Lưu bản nháp/i })).not.toBeDisabled();
  });

  test('clicking Save calls onSaveManual once', () => {
    const onSaveManual = jest.fn();
    render(
      <TemplateStudioHeader
        {...baseProps}
        syncStatus="unsaved"
        hasUnsavedChanges
        onSaveManual={onSaveManual}
      />,
    );
    fireEvent.click(screen.getByRole('button', { name: /Lưu bản nháp/i }));
    expect(onSaveManual).toHaveBeenCalledTimes(1);
  });

  test('editing template name and blurring calls onUpdateTemplateName with trimmed value', () => {
    const onUpdateTemplateName = jest.fn();
    render(
      <TemplateStudioHeader
        {...baseProps}
        syncStatus="synced"
        onUpdateTemplateName={onUpdateTemplateName}
      />,
    );
    const input = screen.getByDisplayValue('Mẫu 2025');
    fireEvent.change(input, { target: { value: '  Mẫu 2026  ' } });
    fireEvent.blur(input);
    expect(onUpdateTemplateName).toHaveBeenCalledWith('Mẫu 2026');
  });

  test('SyncStatusTag renders syncing, unsaved, error, and synced labels', () => {
    const { rerender } = render(<TemplateStudioHeader {...baseProps} syncStatus="syncing" />);
    expect(screen.getByText('Đang lưu...')).toBeInTheDocument();

    rerender(<TemplateStudioHeader {...baseProps} syncStatus="unsaved" />);
    expect(screen.getByText('Chưa lưu thay đổi')).toBeInTheDocument();

    rerender(<TemplateStudioHeader {...baseProps} syncStatus="error" />);
    expect(screen.getByText('Lỗi lưu trữ')).toBeInTheDocument();

    rerender(<TemplateStudioHeader {...baseProps} syncStatus="synced" />);
    expect(screen.getByText('Đã lưu')).toBeInTheDocument();
  });
});

describe('SortableSubSectionRow', () => {
  const baseSub = { id: 'sub-1', name: 'Mô tả', code: 'desc', type: 'text', position: 1 };

  test('applies title preview styles without rendering type or formatted badges', () => {
    render(
      <SortableSubSectionRow
        sectionId="sec-1"
        sub={baseSub}
        block={{
          id: 1,
          block_type: 'text',
          style_config: { title_style: { bold: true, italic: true, color: '#FF0000' } },
          config: {},
        }}
        onUpdateName={jest.fn()}
        onOpenStyleDrawer={jest.fn()}
        onRemove={jest.fn()}
      />,
    );
    expect(screen.queryByText('Đã định dạng')).not.toBeInTheDocument();
    expect(screen.queryByText('Text')).not.toBeInTheDocument();
    const input = screen.getByDisplayValue('Mô tả');
    expect(input).toHaveStyle({ fontWeight: 'bold', fontStyle: 'italic' });
  });

  test('non-persisted block (string id) renders row and forwards unsaved block on click', () => {
    const onOpenStyleDrawer = jest.fn();
    const unsavedBlock = { id: 'custom_sub_123', block_type: 'text', style_config: {}, config: {} };
    render(
      <SortableSubSectionRow
        sectionId="sec-1"
        sub={baseSub}
        block={unsavedBlock}
        onUpdateName={jest.fn()}
        onOpenStyleDrawer={onOpenStyleDrawer}
        onRemove={jest.fn()}
      />,
    );
    const formatBtn = screen.getByRole('button', { name: /Định dạng/i });
    fireEvent.click(formatBtn);
    expect(onOpenStyleDrawer).toHaveBeenCalledWith(unsavedBlock, baseSub);
  });

  test('changing subsection name and blurring calls onUpdateName(sectionId, subId, trimmed, true)', () => {
    const onUpdateName = jest.fn();
    render(
      <SortableSubSectionRow
        sectionId="sec-1"
        sub={baseSub}
        block={{ id: 10, block_type: 'text', style_config: {}, config: {} }}
        onUpdateName={onUpdateName}
        onOpenStyleDrawer={jest.fn()}
        onRemove={jest.fn()}
      />,
    );
    const input = screen.getByDisplayValue('Mô tả');
    fireEvent.change(input, { target: { value: '  Mô tả mới  ' } });
    fireEvent.blur(input);
    expect(onUpdateName).toHaveBeenCalledWith('sec-1', 'sub-1', 'Mô tả mới', true);
  });

  test('hides delete button for protected system block and shows it for reference and custom blocks', () => {
    const { rerender } = render(
      <SortableSubSectionRow
        sectionId="sec-1"
        sub={{ id: 'sub-subj', code: 'subject_name_vi', name: 'Tên môn học TV', position: 1, type: 'text' }}
        block={{ id: 12, code: 'subject_name_vi', block_type: 'text', style_config: {}, config: {} }}
        onUpdateName={jest.fn()}
        onOpenStyleDrawer={jest.fn()}
        onRemove={jest.fn()}
      />,
    );
    expect(screen.queryByRole('img', { name: 'delete' })).toBeNull();

    rerender(
      <SortableSubSectionRow
        sectionId="sec-1"
        sub={{ id: 'sub-ref', name: 'Số tín chỉ', position: 1, type: 'reference' }}
        block={{ id: 11, block_type: 'reference', style_config: {}, config: {} }}
        onUpdateName={jest.fn()}
        onOpenStyleDrawer={jest.fn()}
        onRemove={jest.fn()}
      />,
    );
    expect(screen.getByRole('img', { name: 'delete' })).toBeInTheDocument();

    rerender(
      <SortableSubSectionRow
        sectionId="sec-1"
        sub={baseSub}
        block={{ id: 10, block_type: 'text', style_config: {}, config: {} }}
        onUpdateName={jest.fn()}
        onOpenStyleDrawer={jest.fn()}
        onRemove={jest.fn()}
      />,
    );
    expect(screen.getByRole('img', { name: 'delete' })).toBeInTheDocument();
  });
});

describe('TextEditor', () => {
  beforeEach(() => {
    useSyllabusStore.setState({
      localBlocks: {
        DESC: { data: { content: 'Nội dung ban đầu', requires_update: false } },
      },
      updateLocalBlock: jest.fn(),
    });
  });

  test('renders textarea when display_mode is textarea or undefined', () => {
    render(
      <Form>
        <TextEditor item={{ code: 'DESC', display_mode: 'textarea', place_holder: 'Mô tả' }} basePath={['s', 0]} />
      </Form>,
    );
    expect(screen.getByRole('textbox').tagName).toBe('TEXTAREA');
  });

  test('renders readonly input when display_mode is readonly', () => {
    render(
      <Form initialValues={{ s: [{ content: 'Nội dung cố định' }] }}>
        <TextEditor item={{ code: 'DESC', display_mode: 'readonly' }} basePath={['s', 0]} />
      </Form>,
    );
    const input = screen.getByDisplayValue('Nội dung cố định');
    expect(input).toHaveAttribute('readonly');
  });

  test('typing into textarea calls updateLocalBlock with new content', () => {
    const updateLocalBlock = jest.fn();
    useSyllabusStore.setState({ updateLocalBlock });
    render(
      <Form>
        <TextEditor item={{ code: 'DESC', display_mode: 'textarea' }} basePath={['s', 0]} />
      </Form>,
    );
    fireEvent.change(screen.getByRole('textbox'), { target: { value: 'Mô tả mới' } });
    expect(updateLocalBlock).toHaveBeenCalledWith('DESC', { content: 'Mô tả mới' });
  });

  test('renders empty string cleanly when block content is undefined', () => {
    useSyllabusStore.setState({ localBlocks: {} });
    render(
      <Form>
        <TextEditor item={{ code: 'EMPTY_CODE', display_mode: 'textarea' }} basePath={['s', 0]} />
      </Form>,
    );
    expect(screen.getByRole('textbox')).toHaveValue('');
  });
});
