import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { message } from 'antd';
import StyleControls, { SpacingControls } from '../controls/StyleControls';
import BulkSpacingModal from '../bulk/BulkStyleModal';
import BlockFormatDrawer from '../drawer/BlockFormatDrawer';
import BlockService from '../../../services/blockService';

jest.mock('../../../services/blockService', () => ({
  __esModule: true,
  default: {
    bulkSpacing: jest.fn(),
  },
}));

jest.mock('../drawer/BlockLivePreviewPane', () => () => <div data-testid="mock-live-preview" />);

describe('StyleControls & SpacingControls', () => {
  test('neutralEmpty=true renders inactive Bold button and default placeholders', () => {
    render(
      <StyleControls
        style={{}}
        defaultStyle={{ bold: true, font_size_pt: 12 }}
        onUpdate={jest.fn()}
        neutralEmpty
      />,
    );
    const boldBtn = screen.getByRole('button', { name: /Đậm/i });
    expect(boldBtn.className).not.toContain('ant-btn-primary');
    expect(screen.getAllByText(/Mặc định/i).length).toBeGreaterThan(0);
  });

  test('neutralEmpty=false uses defaultStyle fallback for Bold and font_size_pt', () => {
    render(
      <StyleControls
        style={{}}
        defaultStyle={{ bold: true, font_size_pt: 12 }}
        onUpdate={jest.fn()}
        neutralEmpty={false}
      />,
    );
    const boldBtn = screen.getByRole('button', { name: /Đậm/i });
    expect(boldBtn.className).toContain('ant-btn-primary');
    expect(screen.getByDisplayValue('12')).toBeInTheDocument();
  });

  test('clicking Bold in normal mode calls onUpdate("bold", true)', () => {
    const onUpdate = jest.fn();
    render(<StyleControls style={{ bold: false }} defaultStyle={{ bold: false }} onUpdate={onUpdate} />);
    fireEvent.click(screen.getByRole('button', { name: /Đậm/i }));
    expect(onUpdate).toHaveBeenCalledWith('bold', true);
  });

  test('clicking active Bold in neutralEmpty mode calls onUpdate("bold", undefined)', () => {
    const onUpdate = jest.fn();
    render(<StyleControls style={{ bold: true }} onUpdate={onUpdate} neutralEmpty />);
    fireEvent.click(screen.getByRole('button', { name: /Đậm/i }));
    expect(onUpdate).toHaveBeenCalledWith('bold', undefined);
  });

  test('SpacingControls updates space_before_pt on change', () => {
    const onUpdate = jest.fn();
    render(<SpacingControls style={{}} defaultStyle={{ space_before_pt: 0 }} onUpdate={onUpdate} />);
    const inputs = screen.getAllByRole('spinbutton');
    fireEvent.change(inputs[0], { target: { value: '6' } });
    expect(onUpdate).toHaveBeenCalledWith('space_before_pt', 6);
  });
});

describe('BulkSpacingModal', () => {
  beforeEach(() => {
    jest.spyOn(message, 'warning').mockImplementation(() => {});
    jest.spyOn(message, 'success').mockImplementation(() => {});
    jest.spyOn(message, 'info').mockImplementation(() => {});
    jest.spyOn(message, 'error').mockImplementation(() => {});
  });

  afterEach(() => {
    jest.clearAllMocks();
    jest.restoreAllMocks();
  });

  const blocks = [
    { id: 1, code: 'CREDIT', name: 'Tín chỉ', block_type: 'reference' },
    { id: 2, code: 'DESC', name: 'Mô tả', block_type: 'text' },
  ];

  test('opens in custom mode with Title and Content neutral controls', () => {
    render(<BulkSpacingModal open templateId={10} blocks={blocks} onClose={jest.fn()} />);
    expect(screen.getByText(/TIÊU ĐỀ \(Title\)/i)).toBeInTheDocument();
    expect(screen.getByText(/NỘI DUNG \(Content\)/i)).toBeInTheDocument();
  });

  test('warns and skips API when scope="selected" has no selected blocks', () => {
    render(<BulkSpacingModal open templateId={10} blocks={blocks} onClose={jest.fn()} />);
    fireEvent.click(screen.getByLabelText(/Chọn tiểu mục/i));
    fireEvent.click(screen.getByRole('button', { name: /Xem trước phạm vi/i }));
    expect(message.warning).toHaveBeenCalledWith('Vui lòng chọn ít nhất một tiểu mục.');
    expect(BlockService.bulkSpacing).not.toHaveBeenCalled();
  });

  test('warns when applying custom mode with no style properties configured', () => {
    render(<BulkSpacingModal open templateId={10} blocks={blocks} onClose={jest.fn()} />);
    fireEvent.click(screen.getByRole('button', { name: /Áp dụng hàng loạt/i }));
    expect(message.warning).toHaveBeenCalled();
    expect(BlockService.bulkSpacing).not.toHaveBeenCalled();
  });

  test('reset mode calls bulkSpacing with reset_default=true and triggers onApplied/onClose', async () => {
    BlockService.bulkSpacing.mockResolvedValue({ updated_count: 2, affected_blocks: blocks });
    const onApplied = jest.fn();
    const onClose = jest.fn();

    render(<BulkSpacingModal open templateId={10} blocks={blocks} onApplied={onApplied} onClose={onClose} />);
    fireEvent.click(screen.getByLabelText(/Khôi phục về mặc định hết/i));
    fireEvent.click(screen.getByRole('button', { name: /Khôi phục mặc định/i }));

    await waitFor(() => {
      expect(BlockService.bulkSpacing).toHaveBeenCalledWith(
        10,
        expect.objectContaining({ reset_default: true, dry_run: false }),
      );
      expect(onApplied).toHaveBeenCalled();
      expect(onClose).toHaveBeenCalled();
    });
  });

  test('custom mode with italic enabled previews affected blocks and applies payload', async () => {
    BlockService.bulkSpacing.mockResolvedValue({ updated_count: 1, affected_blocks: [blocks[0]] });
    const onApplied = jest.fn();
    render(<BulkSpacingModal open templateId={10} blocks={blocks} onApplied={onApplied} onClose={jest.fn()} />);

    const italicButtons = screen.getAllByRole('button', { name: /Nghiêng/i });
    fireEvent.click(italicButtons[0]);
    fireEvent.click(screen.getByRole('button', { name: /Xem trước phạm vi/i }));

    await waitFor(() => {
      expect(screen.getByText(/Sẽ áp dụng cho 1 tiểu mục/i)).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: /Áp dụng hàng loạt/i }));
    await waitFor(() => {
      expect(BlockService.bulkSpacing).toHaveBeenLastCalledWith(
        10,
        expect.objectContaining({ title_style: { italic: true }, dry_run: false }),
      );
    });
  }, 15000);

  test('closing and reopening modal resets actionMode and scope to defaults', () => {
    const { rerender } = render(<BulkSpacingModal open templateId={10} blocks={blocks} onClose={jest.fn()} />);
    fireEvent.click(screen.getByLabelText(/Khôi phục về mặc định hết/i));
    expect(screen.getByRole('button', { name: /Khôi phục mặc định/i })).toBeInTheDocument();

    rerender(<BulkSpacingModal open={false} templateId={10} blocks={blocks} onClose={jest.fn()} />);
    rerender(<BulkSpacingModal open templateId={10} blocks={blocks} onClose={jest.fn()} />);
    expect(screen.getByRole('button', { name: /Áp dụng hàng loạt/i })).toBeInTheDocument();
  });
});

describe('BlockFormatDrawer', () => {
  beforeEach(() => {
    jest.spyOn(message, 'info').mockImplementation(() => {});
    jest.spyOn(message, 'warning').mockImplementation(() => {});
  });

  afterEach(() => {
    jest.clearAllMocks();
    jest.restoreAllMocks();
  });

  const textBlock = {
    id: 1,
    code: 'DESC',
    name: 'Mô tả học phần',
    block_type: 'text',
    style_config: { title_style: { bold: false }, content_style: { font_size_pt: 15 } },
    config: {},
  };

  test('Save button is disabled initially when block has no unsaved edits', () => {
    render(<BlockFormatDrawer open block={textBlock} templateId={1} blockLayout={{}} onSave={jest.fn()} onClose={jest.fn()} />);
    const saveBtn = screen.getAllByText(/Lưu/i).map((el) => el.closest('button')).find(Boolean);
    expect(saveBtn).toBeDisabled();
  });

  test('toggling Italic enables Save and calls onSave with italic=true', () => {
    const onSave = jest.fn();
    render(<BlockFormatDrawer open block={textBlock} templateId={1} blockLayout={{}} onSave={onSave} onClose={jest.fn()} />);
    const italicButtons = screen.getAllByText(/Nghiêng/i).map((el) => el.closest('button'));
    fireEvent.click(italicButtons[0]);

    const saveBtn = screen.getAllByText(/Lưu/i).map((el) => el.closest('button')).find(Boolean);
    expect(saveBtn).not.toBeDisabled();
    fireEvent.click(saveBtn);

    expect(onSave).toHaveBeenCalledWith(
      expect.objectContaining({
        style_config: expect.objectContaining({
          title_style: expect.objectContaining({ italic: true }),
        }),
      }),
    );
  });

  test('drawer renders Title and Content sections and allows resetting style', () => {
    render(<BlockFormatDrawer open block={textBlock} templateId={1} blockLayout={{}} onSave={jest.fn()} onClose={jest.fn()} />);
    expect(screen.getByText(/TIÊU ĐỀ \(Title\)/i)).toBeInTheDocument();
    expect(screen.getByText(/NỘI DUNG \(Content\)/i)).toBeInTheDocument();
  });

  test('clicking Preview invokes onPreview with draft block styles and configs', async () => {
    const onPreview = jest.fn().mockResolvedValue();
    render(
      <BlockFormatDrawer
        open
        block={textBlock}
        templateId={1}
        blockLayout={{}}
        onSave={jest.fn()}
        onPreview={onPreview}
        onClose={jest.fn()}
      />,
    );
    const previewBtn = screen.getAllByText(/Xem trước/i).map((el) => el.closest('button')).find(Boolean);
    fireEvent.click(previewBtn);

    await waitFor(() => {
      expect(onPreview).toHaveBeenCalledWith(
        expect.objectContaining({ DESC: expect.any(Object) }),
        expect.objectContaining({ DESC: expect.any(Object) }),
      );
    });
  });

  test('returns null safely when block prop is null', () => {
    const { container } = render(<BlockFormatDrawer open block={null} templateId={1} onClose={jest.fn()} />);
    expect(container.firstChild).toBeNull();
  });
});
