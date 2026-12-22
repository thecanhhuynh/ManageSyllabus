import { renderHook, act } from '@testing-library/react';
import { message } from 'antd';
import TemplateStyleService from '../../../../../services/templateStyleService';
import useTemplateDocxPreview, { clearDocxPreviewCache } from '../useTemplateDocxPreview';

jest.mock('../../../../../services/templateStyleService', () => ({
  __esModule: true,
  default: {
    previewStyle: jest.fn(),
  },
}));

jest.mock('docx-preview', () => ({
  renderAsync: jest.fn(),
}));

describe('useTemplateDocxPreview', () => {
  beforeEach(async () => {
    clearDocxPreviewCache();
    const docxPreview = await import('docx-preview');
    docxPreview.renderAsync.mockImplementation(async (_blob, container) => {
      container.innerHTML =
        '<section class="docx-preview"><footer><span>1</span><span>/</span><span>1</span></footer></section>' +
        '<section class="docx-preview"><footer><span>1</span><span>/</span><span>1</span></footer></section>';
    });
    jest.spyOn(message, 'success').mockImplementation(() => {});
    jest.spyOn(message, 'warning').mockImplementation(() => {});
    jest.spyOn(message, 'error').mockImplementation(() => {});
    global.fetch = jest.fn().mockResolvedValue({
      ok: true,
      blob: async () => new Blob(['docx']),
    });
  });

  afterEach(() => {
    jest.clearAllMocks();
    jest.restoreAllMocks();
  });

  test('handlePreviewDocx sends merged block_styles and block_configs', async () => {
    TemplateStyleService.previewStyle.mockResolvedValue({ preview_url: 'http://example.com/a.docx' });
    const setActionLoading = jest.fn();
    const { result } = renderHook(() =>
      useTemplateDocxPreview(7, [{ code: 'CREDIT', style_config: { bold: true }, config: { display_type: 'TABLE' } }], {}, setActionLoading),
    );
    result.current.docxContainerRef.current = document.createElement('div');

    await act(async () => {
      await result.current.handlePreviewDocx();
    });

    expect(TemplateStyleService.previewStyle).toHaveBeenCalledWith(
      7,
      expect.objectContaining({
        block_styles: { CREDIT: { bold: true } },
        block_configs: { CREDIT: { display_type: 'TABLE' } },
      }),
    );
    expect(result.current.hasDocxRendered).toBe(true);
  });

  test('handlePreviewFromDrawer opens modal and overrides active block', async () => {
    TemplateStyleService.previewStyle.mockResolvedValue({ preview_url: 'http://example.com/p.docx' });
    const { result } = renderHook(() => useTemplateDocxPreview(7, [], { page_size: 'A4' }, jest.fn()));
    result.current.docxContainerRef.current = document.createElement('div');

    await act(async () => {
      await result.current.handlePreviewFromDrawer({ CREDIT: { italic: true } }, { CREDIT: { display_type: 'TEXT' } });
    });

    expect(result.current.docxPreviewModalOpen).toBe(true);
    expect(TemplateStyleService.previewStyle).toHaveBeenCalledWith(
      7,
      expect.objectContaining({
        block_styles: { CREDIT: { italic: true } },
        block_configs: { CREDIT: { display_type: 'TEXT' } },
      }),
    );
  });

  test('handlePreviewDocx shows error and resets loading on rejection or fetch failure', async () => {
    const setActionLoading = jest.fn();
    TemplateStyleService.previewStyle.mockRejectedValue(new Error('Network down'));
    const { result } = renderHook(() => useTemplateDocxPreview(7, [], {}, setActionLoading));

    await act(async () => {
      await result.current.handlePreviewDocx();
    });
    expect(message.error).toHaveBeenCalledWith('Network down');
    expect(setActionLoading).toHaveBeenLastCalledWith(false);
  });

  test('handleDownloadDocx clicks anchor when previewUrl exists and skips when null', async () => {
    const clickSpy = jest.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {});
    TemplateStyleService.previewStyle.mockResolvedValue({ preview_url: 'http://example.com/dl.docx' });
    const { result } = renderHook(() => useTemplateDocxPreview(7, [], {}, jest.fn()));
    result.current.docxContainerRef.current = document.createElement('div');

    act(() => {
      result.current.handleDownloadDocx();
    });
    expect(clickSpy).not.toHaveBeenCalled();

    await act(async () => {
      await result.current.handlePreviewDocx();
    });
    act(() => {
      result.current.handleDownloadDocx();
    });
    expect(clickSpy).toHaveBeenCalledTimes(1);
  });

  test('syncRenderedPageNumbers updates footer page numbers to 1/2 and 2/2', async () => {
    TemplateStyleService.previewStyle.mockResolvedValue({ preview_url: 'http://example.com/p.docx' });
    const { result } = renderHook(() => useTemplateDocxPreview(7, [], {}, jest.fn()));
    const container = document.createElement('div');
    result.current.docxContainerRef.current = container;

    await act(async () => {
      await result.current.handleOpenDocxPreviewModal();
    });

    expect(container.textContent).toContain('1/2');
    expect(container.textContent).toContain('2/2');
  });

  test('handlePreviewFromMainDrawer merges main_sections_style override', async () => {
    TemplateStyleService.previewStyle.mockResolvedValue({ preview_url: 'http://example.com/m.docx' });
    const { result } = renderHook(() => useTemplateDocxPreview(7, [], {}, jest.fn()));
    result.current.docxContainerRef.current = document.createElement('div');

    await act(async () => {
      await result.current.handlePreviewFromMainDrawer({ bold: true }, { id: 3 });
    });

    expect(TemplateStyleService.previewStyle).toHaveBeenCalledWith(
      7,
      expect.objectContaining({
        main_sections_style: { '3': { bold: true } },
      }),
    );
  });

  test('sends current preview_sections payload and fetches DOCX with no-store cache', async () => {
    TemplateStyleService.previewStyle.mockResolvedValue({ preview_url: 'http://example.com/fresh.docx' });
    const sections = [
      {
        id: 1,
        code: 'M1',
        name: 'Phần 1',
        position: 1,
        sub_sections: [{ id: 10, code: 'S1', name: 'Mục còn lại', type: 'text', position: 1 }],
      },
    ];
    const { result } = renderHook(() => useTemplateDocxPreview(7, [], {}, jest.fn(), sections));
    result.current.docxContainerRef.current = document.createElement('div');

    await act(async () => {
      await result.current.handleOpenDocxPreviewModal();
    });

    expect(TemplateStyleService.previewStyle).toHaveBeenCalledWith(
      7,
      expect.objectContaining({
        preview_sections: [
          expect.objectContaining({
            code: 'M1',
            sub_sections: [expect.objectContaining({ code: 'S1' })],
          }),
        ],
      }),
    );
    expect(global.fetch).toHaveBeenCalledWith('http://example.com/fresh.docx', { cache: 'no-store' });
  });

  test('skips API call when reopening unchanged preview and refetches when force=true', async () => {
    TemplateStyleService.previewStyle.mockResolvedValue({ preview_url: 'http://example.com/cached.docx' });
    const { result } = renderHook(() => useTemplateDocxPreview(7, [], { font: 'Arial' }, jest.fn()));
    const container = document.createElement('div');
    result.current.docxContainerRef.current = container;

    await act(async () => {
      await result.current.handleOpenDocxPreviewModal();
    });
    container.appendChild(document.createElement('section'));
    expect(TemplateStyleService.previewStyle).toHaveBeenCalledTimes(1);

    await act(async () => {
      await result.current.handleOpenDocxPreviewModal();
    });
    expect(TemplateStyleService.previewStyle).toHaveBeenCalledTimes(1);

    await act(async () => {
      await result.current.handlePreviewDocx({ force: true });
    });
    expect(TemplateStyleService.previewStyle).toHaveBeenCalledTimes(2);
  });

  test('reuses cached DOCX blob from LRU cache on A -> B -> A without extra API calls', async () => {
    TemplateStyleService.previewStyle
      .mockResolvedValueOnce({ preview_url: 'http://example.com/a.docx' })
      .mockResolvedValueOnce({ preview_url: 'http://example.com/b.docx' });
    const { result, rerender } = renderHook(
      ({ layout }) => useTemplateDocxPreview(7, [], layout, jest.fn()),
      { initialProps: { layout: { font: 'Times New Roman' } } },
    );
    result.current.docxContainerRef.current = document.createElement('div');

    await act(async () => {
      await result.current.handlePreviewDocx();
    });
    expect(TemplateStyleService.previewStyle).toHaveBeenCalledTimes(1);
    expect(global.fetch).toHaveBeenCalledTimes(1);

    rerender({ layout: { font: 'Arial' } });
    await act(async () => {
      await result.current.handlePreviewDocx();
    });
    expect(TemplateStyleService.previewStyle).toHaveBeenCalledTimes(2);
    expect(global.fetch).toHaveBeenCalledTimes(2);

    rerender({ layout: { font: 'Times New Roman' } });
    await act(async () => {
      await result.current.handlePreviewDocx();
    });
    expect(TemplateStyleService.previewStyle).toHaveBeenCalledTimes(2);
    expect(global.fetch).toHaveBeenCalledTimes(2);
    expect(result.current.previewUrl).toBe('http://example.com/a.docx');
  });
});
