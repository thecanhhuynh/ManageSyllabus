import { authApis } from '../../config/Apis';
import TemplateStyleService from '../templateStyleService';
import BlockService, { previewInlineBlock } from '../blockService';
import CustomColumnService from '../customColumnService';
import HeaderFooterService from '../headerFooterService';
import SignatureService from '../signatureService';
import TeachingActivityService from '../teachingActivityService';

jest.mock('../../config/Apis', () => {
  const actual = jest.requireActual('../../config/Apis');
  return {
    ...actual,
    authApis: jest.fn(),
  };
});

describe('Frontend API Services', () => {
  let mockClient;

  beforeEach(() => {
    mockClient = {
      get: jest.fn(),
      post: jest.fn(),
      patch: jest.fn(),
      delete: jest.fn(),
    };
    authApis.mockReturnValue(mockClient);
  });

  afterEach(() => {
    jest.clearAllMocks();
  });

  test('BlockService.getBlocks fetches blocks or returns [] when templateId is null', async () => {
    expect(await BlockService.getBlocks(null)).toEqual([]);
    expect(mockClient.get).not.toHaveBeenCalled();

    mockClient.get.mockResolvedValue({ data: [{ id: 1 }] });
    expect(await BlockService.getBlocks(1)).toEqual([{ id: 1 }]);
  });

  test('BlockService.createBlock posts payload or returns null when args missing', async () => {
    expect(await BlockService.createBlock(null, { name: 'B1' })).toBeNull();
    mockClient.post.mockResolvedValue({ data: { id: 1, name: 'B1' } });
    expect(await BlockService.createBlock(1, { name: 'B1' })).toEqual({ id: 1, name: 'B1' });
  });

  test('BlockService.updateBlock patches block detail', async () => {
    expect(await BlockService.updateBlock(null, {})).toBeNull();
    mockClient.patch.mockResolvedValue({ data: { id: 10 } });
    expect(await BlockService.updateBlock(10, { style_config: {} })).toEqual({ id: 10 });
  });

  test('BlockService.deleteBlock deletes or returns false when blockId is null', async () => {
    expect(await BlockService.deleteBlock(null)).toBe(false);
    mockClient.delete.mockResolvedValue({});
    expect(await BlockService.deleteBlock(10)).toBe(true);
  });

  test('BlockService.reorderBlocks posts blocks list', async () => {
    expect(await BlockService.reorderBlocks(null, [])).toBeNull();
    mockClient.post.mockResolvedValue({ data: { ok: true } });
    expect(await BlockService.reorderBlocks(1, [{ id: 1, position: 2 }])).toEqual({ ok: true });
    expect(mockClient.post).toHaveBeenCalledWith(expect.stringContaining('/templates/1/'), {
      blocks: [{ id: 1, position: 2 }],
    });
  });

  test('BlockService.batchSaveBlock posts batch payload or returns null', async () => {
    expect(await BlockService.batchSaveBlock(1, null, {})).toBeNull();
    mockClient.post.mockResolvedValue({ data: { saved: true } });
    expect(await BlockService.batchSaveBlock(1, 2, { style_config: {} })).toEqual({ saved: true });
    expect(mockClient.post).toHaveBeenCalledWith('/templates/1/blocks/2/batch-save/', { style_config: {} });
  });

  test('BlockService.bulkSpacing and rollbackBulkSpacing call expected endpoints', async () => {
    expect(await BlockService.bulkSpacing(null, {})).toBeNull();
    expect(await BlockService.rollbackBulkSpacing(null)).toBeNull();

    mockClient.post.mockResolvedValue({ data: { updated_count: 4 } });
    expect(await BlockService.bulkSpacing(1, { scope: 'all' })).toEqual({ updated_count: 4 });
    expect(await BlockService.rollbackBulkSpacing(1)).toEqual({ updated_count: 4 });
  });

  test('previewInlineBlock posts style_config, custom_columns, with_context, config', async () => {
    expect(await previewInlineBlock(null, 2, {})).toBeNull();
    mockClient.post.mockResolvedValue({ data: { html: '<p>ok</p>' } });
    const res = await previewInlineBlock(1, 2, { bold: true }, [], true, { display_type: 'TABLE' });
    expect(res).toEqual({ html: '<p>ok</p>' });
    expect(mockClient.post).toHaveBeenCalledWith('/templates/1/blocks/2/preview-inline/', {
      style_config: { bold: true },
      with_context: true,
      custom_columns: [],
      config: { display_type: 'TABLE' },
    });
  });

  test('TemplateStyleService.getStyleConfig gets config or throws on invalid id', async () => {
    await expect(TemplateStyleService.getStyleConfig(null)).rejects.toThrow();
    mockClient.get.mockResolvedValue({ data: { version: '2.1' } });
    expect(await TemplateStyleService.getStyleConfig(1)).toEqual({ version: '2.1' });
  });

  test('TemplateStyleService.saveDraftStyle sends only block_layout without options', async () => {
    await expect(TemplateStyleService.saveDraftStyle(1, null)).rejects.toThrow();
    mockClient.patch.mockResolvedValue({ data: { ok: true } });
    await TemplateStyleService.saveDraftStyle(1, { version: '2.1' });
    expect(mockClient.patch).toHaveBeenCalledWith(expect.stringContaining('/templates/1/'), {
      block_layout: { version: '2.1' },
    });
  });

  test('TemplateStyleService.saveDraftStyle forwards notify and sync_syllabuses', async () => {
    mockClient.patch.mockResolvedValue({ data: { ok: true } });
    await TemplateStyleService.saveDraftStyle(1, { version: '2.1' }, { notify: true, sync_syllabuses: true });
    expect(mockClient.patch).toHaveBeenCalledWith(expect.stringContaining('/templates/1/'), {
      block_layout: { version: '2.1' },
      notify: true,
      sync_syllabuses: true,
    });
  });

  test('TemplateStyleService.publishStyle posts block_layout or throws on missing args', async () => {
    await expect(TemplateStyleService.publishStyle(1, null)).rejects.toThrow();
    mockClient.post.mockResolvedValue({ data: { published: true } });
    expect(await TemplateStyleService.publishStyle(1, { v: 1 })).toEqual({ published: true });
  });

  test('TemplateStyleService.uploadAndCleanDocx uploads FormData with multipart header', async () => {
    await expect(TemplateStyleService.uploadAndCleanDocx(1, null)).rejects.toThrow();
    mockClient.post.mockResolvedValue({ data: { cleaned: true } });
    const file = new File(['x'], 'a.docx');
    expect(await TemplateStyleService.uploadAndCleanDocx(1, file)).toEqual({ cleaned: true });
    expect(mockClient.post).toHaveBeenCalledWith(
      expect.stringContaining('/templates/1/'),
      expect.any(FormData),
      { headers: { 'Content-Type': 'multipart/form-data' } },
    );
  });

  test('TemplateStyleService.previewStyle and updateMainSectionStyle call endpoints', async () => {
    await expect(TemplateStyleService.previewStyle(null)).rejects.toThrow();
    await expect(TemplateStyleService.updateMainSectionStyle(1, null, {})).rejects.toThrow();

    mockClient.post.mockResolvedValue({ data: { preview_url: '/p.docx' } });
    mockClient.patch.mockResolvedValue({ data: { id: 3 } });
    expect(await TemplateStyleService.previewStyle(1, { a: 1 }, 5)).toEqual({ preview_url: '/p.docx' });
    expect(await TemplateStyleService.updateMainSectionStyle(1, 3, { bold: true })).toEqual({ id: 3 });
  });

  test('CustomColumnService.getCustomColumns sends optional table_code param', async () => {
    expect(await CustomColumnService.getCustomColumns(null)).toEqual([]);
    mockClient.get.mockResolvedValue({ data: [{ id: 1 }] });
    expect(await CustomColumnService.getCustomColumns(1, 'credit')).toEqual([{ id: 1 }]);
    expect(mockClient.get).toHaveBeenCalledWith(expect.stringContaining('/templates/1/'), {
      params: { table_code: 'credit' },
    });
  });

  test('CustomColumnService.createCustomColumn posts data', async () => {
    expect(await CustomColumnService.createCustomColumn(1, null)).toBeNull();
    mockClient.post.mockResolvedValue({ data: { id: 5 } });
    expect(await CustomColumnService.createCustomColumn(1, { table_code: 'credit' })).toEqual({ id: 5 });
  });

  test('CustomColumnService.updateCustomColumn patches detail', async () => {
    expect(await CustomColumnService.updateCustomColumn(null, {})).toBeNull();
    mockClient.patch.mockResolvedValue({ data: { id: 5 } });
    expect(await CustomColumnService.updateCustomColumn(5, { column_label: 'Mới' })).toEqual({ id: 5 });
  });

  test('CustomColumnService.delete and deleteCustomColumn call delete', async () => {
    expect(await CustomColumnService.delete(null)).toBeNull();
    expect(await CustomColumnService.deleteCustomColumn(null)).toBe(false);
    mockClient.delete.mockResolvedValue({ data: { deleted: true } });
    expect(await CustomColumnService.delete(5)).toEqual({ deleted: true });
    expect(await CustomColumnService.deleteCustomColumn(5)).toBe(true);
  });

  test('CustomColumnService.getCustomValues and saveCustomValues', async () => {
    expect(await CustomColumnService.getCustomValues(null)).toEqual([]);
    expect(await CustomColumnService.saveCustomValues(null, [])).toBeNull();
    mockClient.get.mockResolvedValue({ data: [] });
    mockClient.post.mockResolvedValue({ data: { ok: true } });
    expect(await CustomColumnService.getCustomValues(10, 'credit', '1')).toEqual([]);
    expect(await CustomColumnService.saveCustomValues(10, [{ column: 5, object_id: '1', value: 'OK' }])).toEqual({
      ok: true,
    });
  });

  test('HeaderFooterService.getHeaderFooter returns data or {} on null id', async () => {
    expect(await HeaderFooterService.getHeaderFooter(null)).toEqual({});
    mockClient.get.mockResolvedValue({ data: { header: {} } });
    expect(await HeaderFooterService.getHeaderFooter(1)).toEqual({ header: {} });
  });

  test('HeaderFooterService.updateHeaderFooter patches config', async () => {
    expect(await HeaderFooterService.updateHeaderFooter(1, null)).toBeNull();
    mockClient.patch.mockResolvedValue({ data: { ok: true } });
    expect(await HeaderFooterService.updateHeaderFooter(1, { header: {}, footer: {} })).toEqual({ ok: true });
  });

  test('HeaderFooterService.uploadLogo posts FormData', async () => {
    expect(await HeaderFooterService.uploadLogo(1, null)).toBeNull();
    mockClient.post.mockResolvedValue({ data: { logo_url: '/logo.png' } });
    const file = new File(['img'], 'logo.png');
    expect(await HeaderFooterService.uploadLogo(1, file)).toEqual({ logo_url: '/logo.png' });
  });

  test('HeaderFooterService.deleteLogo calls delete endpoint', async () => {
    expect(await HeaderFooterService.deleteLogo(null)).toBeNull();
    mockClient.delete.mockResolvedValue({ data: { ok: true } });
    expect(await HeaderFooterService.deleteLogo(1)).toEqual({ ok: true });
  });

  test('SignatureService user signature CRUD', async () => {
    expect(await SignatureService.saveUserSignature(null)).toBeNull();
    mockClient.get.mockResolvedValue({ data: { url: '/sig.png' } });
    mockClient.post.mockResolvedValue({ data: { saved: true } });
    mockClient.delete.mockResolvedValue({ data: { deleted: true } });

    expect(await SignatureService.getUserSignature()).toEqual({ url: '/sig.png' });
    expect(await SignatureService.saveUserSignature('data:image/png;base64,abc')).toEqual({ saved: true });
    expect(await SignatureService.deleteUserSignature()).toEqual({ deleted: true });
  });

  test('SignatureService.approveSyllabus posts approve', async () => {
    expect(await SignatureService.approveSyllabus(null)).toBeNull();
    mockClient.post.mockResolvedValue({ data: { status: 'Approved' } });
    expect(await SignatureService.approveSyllabus(1)).toEqual({ status: 'Approved' });
  });

  test('SignatureService.unapproveSyllabus trims and sends reason', async () => {
    expect(await SignatureService.unapproveSyllabus(null, 'x')).toBeNull();
    mockClient.post.mockResolvedValue({ data: { status: 'Draft' } });
    await SignatureService.unapproveSyllabus(1, '  Thiếu CLO  ');
    expect(mockClient.post).toHaveBeenCalledWith(expect.stringContaining('/1/'), { reason: 'Thiếu CLO' });
  });

  test('SignatureService.getSyllabusSignatures and checkValidationStatus', async () => {
    expect(await SignatureService.getSyllabusSignatures(null)).toEqual([]);
    expect(await SignatureService.checkValidationStatus(null)).toEqual({ is_complete: false, missing_items: [] });
    mockClient.get.mockResolvedValue({ data: { is_complete: true, missing_items: [] } });
    expect(await SignatureService.checkValidationStatus(1)).toEqual({ is_complete: true, missing_items: [] });
  });

  test('SignatureService.signSyllabus posts signature payload', async () => {
    expect(await SignatureService.signSyllabus(1, null)).toBeNull();
    mockClient.post.mockResolvedValue({ data: { signed: true } });
    expect(await SignatureService.signSyllabus(1, { role: 'lecturer' })).toEqual({ signed: true });
  });

  test('SignatureService.signSyllabus propagates HTTP 400 error', async () => {
    mockClient.post.mockRejectedValue(new Error('HTTP 400'));
    await expect(SignatureService.signSyllabus(1, { role: 'lecturer' })).rejects.toThrow('HTTP 400');
  });

  test('TeachingActivityService.getScheduleGroups returns array when valid', async () => {
    mockClient.get.mockResolvedValue({ data: [{ id: 1, name: 'Buổi sáng' }] });
    expect(await TeachingActivityService.getScheduleGroups()).toEqual([{ id: 1, name: 'Buổi sáng' }]);
  });

  test('TeachingActivityService.getScheduleGroups returns [] when response is non-array', async () => {
    mockClient.get.mockResolvedValue({ data: null });
    expect(await TeachingActivityService.getScheduleGroups()).toEqual([]);
  });
});
