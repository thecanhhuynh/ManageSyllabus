import React from "react";
import { render, screen, fireEvent } from "@testing-library/react";
import { DisplayTypeSection, LIST_BULLET_OPTIONS } from "../sections/DisplayTypeSection";
import { CustomColumnSection } from "../sections/CustomColumnSection";
import { BlockAdvancedOptionsSection } from "../sections/BlockAdvancedOptionsSection";
import { SpacingControls } from "../controls/StyleControls";
import FooterFormTab from "../../header_footer/tabs/FooterFormTab";
import { OptionPillGroup } from "../../common";
import {
  normalizeHeaderConfig,
  normalizeFooterConfig,
} from "../../header_footer/config/headerFooterDefaults";

describe("HCMOU Config Controls (12 items)", () => {
  test("LIST_BULLET_OPTIONS includes alpha_lower and alpha_upper", () => {
    const values = LIST_BULLET_OPTIONS.map((o) => o.value);
    expect(values).toContain("alpha_lower");
    expect(values).toContain("alpha_upper");
  });

  test("DisplayTypeSection renders selection checkbox modes and symbol selectors", () => {
    const setDisplayType = jest.fn();
    const onUpdateAdvanced = jest.fn();
    render(
      <DisplayTypeSection
        displayType="CHECKBOX_HORIZONTAL"
        setDisplayType={setDisplayType}
        tableCode="teaching_methods"
        blockType="selection"
        isDisplayTypeSupported={true}
        advancedConfig={{ checked_symbol: "X", unchecked_symbol: "☐" }}
        onUpdateAdvanced={onUpdateAdvanced}
      />
    );

    expect(screen.getByText(/Ô đánh dấu ngang/i)).toBeInTheDocument();
    expect(screen.getByText(/Ô đánh dấu chia 2 cột/i)).toBeInTheDocument();
    expect(screen.getByText(/Ký hiệu đã chọn:/i)).toBeInTheDocument();

    fireEvent.click(screen.getByText(/Ô đánh dấu chia 2 cột/i));
    expect(setDisplayType).toHaveBeenCalledWith("CHECKBOX_GRID_2COL");
  });

  test("BlockAdvancedOptionsSection renders numbering, pagination, header bold, intro and matrix controls without inner border option", () => {
    const onUpdate = jest.fn();
    render(
      <BlockAdvancedOptionsSection
        advancedConfig={{
          numbering_mode: "auto",
          indent_left: 0,
          prevent_row_split: true,
          repeat_table_header: true,
          table_header_bold: null,
          intro_text: "",
          matrix_column_widths: "",
        }}
        onUpdate={onUpdate}
        isTableBlock={true}
        tableCode="course_learning_outcomes"
      />
    );

    expect(screen.getByText(/Đánh số mục:/i)).toBeInTheDocument();
    expect(screen.getByText(/Giữ nguyên hàng khi sang trang/i)).toBeInTheDocument();
    expect(screen.getByText(/Lặp lại tiêu đề bảng ở trang mới/i)).toBeInTheDocument();
    expect(screen.getByText(/In đậm tiêu đề bảng:/i)).toBeInTheDocument();
    expect(screen.queryByText(/Đường kẻ ngang bảng:/i)).not.toBeInTheDocument();
    expect(screen.getByText(/Câu dẫn trước bảng:/i)).toBeInTheDocument();
    expect(screen.getByText(/Độ rộng cột Ma trận CLO–PLO/i)).toBeInTheDocument();

    fireEvent.click(screen.getByText("Không"));
    expect(onUpdate).toHaveBeenCalledWith("numbering_mode", "none");
  });

  test("SpacingControls renders numeric input for line_spacing instead of dropdown", () => {
    const onUpdate = jest.fn();
    render(
      <SpacingControls
        style={{ line_spacing: 1.15 }}
        defaultStyle={{ line_spacing: 1.15, space_before_pt: 0, space_after_pt: 6 }}
        onUpdate={onUpdate}
      />
    );

    const spinbuttons = screen.getAllByRole("spinbutton");
    expect(spinbuttons).toHaveLength(3);
    fireEvent.change(spinbuttons[0], { target: { value: "1.35" } });
    expect(onUpdate).toHaveBeenCalledWith("line_spacing", 1.35);
  });

  test("headerFooterDefaults normalizes show_appendix_box, signature border and page_number", () => {
    const header = normalizeHeaderConfig({
      header: { show_appendix_box: false, appendix_text: "" },
    });
    expect(header.show_appendix_box).toBe(false);
    expect(header.appendix_text).toBe("");

    const footer = normalizeFooterConfig({
      footer: {
        signature_border_style: "none",
        page_number: {
          enabled: true,
          position: "header",
          alignment: "center",
          format: "plain",
          hide_on_first_page: true,
        },
      },
    });
    expect(footer.signature_border_style).toBe("none");
    expect(footer.signature_table.border_style).toBe("none");
    expect(footer.page_number.position).toBe("header");
    expect(footer.page_number.format).toBe("plain");
    expect(footer.page_number.hide_on_first_page).toBe(true);
  });

  test("normalizeHeaderConfig normalizes divider_line width, size, and spacing", () => {
    const header = normalizeHeaderConfig({
      header: {
        divider_line: {
          enabled: true,
          width_percent: 38,
          size_pt: 0.5,
          space_after_pt: 12,
        },
      },
    });
    expect(header.divider_line.enabled).toBe(true);
    expect(header.divider_line.width_percent).toBe(38);
    expect(header.divider_line.size_pt).toBe(0.5);
    expect(header.divider_line.space_after_pt).toBe(12);
  });

  test("OptionPillGroup toggles selection cleanly", () => {
    const onSelect = jest.fn();
    render(
      <OptionPillGroup
        columns={2}
        options={[
          { value: "plain", label: "Số trang (2)" },
          { value: "page_of_total", label: "Trang 2 / 5" },
        ]}
        value="plain"
        onChange={onSelect}
      />
    );
    fireEvent.click(screen.getByRole("radio", { name: "Trang 2 / 5" }));
    expect(onSelect).toHaveBeenCalledWith("page_of_total");
  });

  test("FooterFormTab renders compact page number pills and updates footer config", () => {
    const setFooter = jest.fn();
    render(
      <FooterFormTab
        footer={{
          date_line: { text: "TP.HCM, ngày {DD} tháng {MM} năm {YYYY}" },
          signature_table: { border_style: "none", columns: [] },
          page_number: {
            enabled: true,
            position: "header",
            alignment: "center",
            format: "plain",
            hide_on_first_page: true,
          },
        }}
        setFooter={setFooter}
      />
    );
    expect(screen.getByText("Đầu trang")).toHaveAttribute("aria-checked", "true");
    expect(screen.getByText("Số trang (2)")).toHaveAttribute("aria-checked", "true");
    fireEvent.click(screen.getByText("Cuối trang"));
    expect(setFooter).toHaveBeenCalled();
  });

  test("DisplayTypeSection renders list_indent_pt numeric control when bullet picker is shown", () => {
    const onUpdateAdvanced = jest.fn();
    render(
      <DisplayTypeSection
        displayType="TEXT"
        setDisplayType={jest.fn()}
        listBullet="alpha_lower"
        setListBullet={jest.fn()}
        tableCode="lecturer_info"
        blockType="reference"
        isDisplayTypeSupported={true}
        advancedConfig={{ list_indent_pt: 0 }}
        onUpdateAdvanced={onUpdateAdvanced}
      />
    );

    expect(screen.getByText(/Thụt lề danh sách \(pt\):/i)).toBeInTheDocument();
    const indentInput = screen.getByDisplayValue("0");
    fireEvent.change(indentInput, { target: { value: "18" } });
    expect(onUpdateAdvanced).toHaveBeenCalledWith("list_indent_pt", 18);
  });

  test("DisplayTypeSection checks INLINE_TEXT radio for legacy TABLE selection value", () => {
    render(
      <DisplayTypeSection
        displayType="TABLE"
        setDisplayType={jest.fn()}
        tableCode="language"
        blockType="selection"
        isDisplayTypeSupported={true}
        advancedConfig={{}}
        onUpdateAdvanced={jest.fn()}
      />
    );

    const inlineRadio = screen.getByDisplayValue("INLINE_TEXT");
    expect(inlineRadio.checked).toBe(true);
  });

  test("CustomColumnSection renders text-mode labels for lecturer_info and credit", () => {
    const onOpenAdd = jest.fn();
    render(
      <CustomColumnSection
        tableCode="lecturer_info"
        baseColCount={4}
        supportsCustomColumn={true}
        isNested={false}
        isTextMode={true}
        draftCustomColumns={[]}
        onOpenAdd={onOpenAdd}
        onEditColumn={jest.fn()}
        onDeleteColumn={jest.fn()}
      />
    );

    expect(screen.getByText("Dòng thông tin bổ sung")).toBeInTheDocument();
    expect(screen.getByText(/Chưa có dòng thông tin bổ sung nào\./i)).toBeInTheDocument();
    fireEvent.click(screen.getByText(/Thêm dòng mới/i).closest("button"));
    expect(onOpenAdd).toHaveBeenCalledTimes(1);
  });
});
