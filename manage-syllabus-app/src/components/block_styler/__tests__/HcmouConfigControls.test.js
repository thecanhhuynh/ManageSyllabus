import React from "react";
import { render, screen, fireEvent } from "@testing-library/react";
import { DisplayTypeSection, LIST_BULLET_OPTIONS } from "../sections/DisplayTypeSection";
import { BlockAdvancedOptionsSection } from "../sections/BlockAdvancedOptionsSection";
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

    expect(screen.getByText(/Ô đánh dấu hàng ngang/i)).toBeInTheDocument();
    expect(screen.getByText(/Ô đánh dấu lưới 2 cột/i)).toBeInTheDocument();
    expect(screen.getByText(/Ký hiệu đã chọn:/i)).toBeInTheDocument();

    fireEvent.click(screen.getByText(/Ô đánh dấu lưới 2 cột/i));
    expect(setDisplayType).toHaveBeenCalledWith("CHECKBOX_GRID_2COL");
  });

  test("BlockAdvancedOptionsSection renders numbering, pagination, header bold, intro and matrix controls", () => {
    const onUpdate = jest.fn();
    render(
      <BlockAdvancedOptionsSection
        advancedConfig={{
          numbering_mode: "auto",
          indent_left: 0,
          prevent_row_split: true,
          repeat_table_header: true,
          table_header_bold: null,
          inner_h_border_style: "solid",
          intro_text: "",
          matrix_column_widths: "",
        }}
        onUpdate={onUpdate}
        isTableBlock={true}
        tableCode="course_learning_outcomes"
      />
    );

    expect(screen.getByText(/Đánh số tiểu mục:/i)).toBeInTheDocument();
    expect(screen.getByText(/Chống cắt ngang hàng bảng/i)).toBeInTheDocument();
    expect(screen.getByText(/Lặp tiêu đề bảng khi sang trang/i)).toBeInTheDocument();
    expect(screen.getByText(/In đậm tiêu đề bảng:/i)).toBeInTheDocument();
    expect(screen.getByText(/Kẻ ngang trong bảng:/i)).toBeInTheDocument();
    expect(screen.getByText(/Dòng dẫn mở đầu trên bảng:/i)).toBeInTheDocument();
    expect(screen.getByText(/Độ rộng cột Ma trận CLO–PLO/i)).toBeInTheDocument();

    fireEvent.click(screen.getByText("Ẩn số"));
    expect(onUpdate).toHaveBeenCalledWith("numbering_mode", "none");

    fireEvent.click(screen.getByText("Nét đứt"));
    expect(onUpdate).toHaveBeenCalledWith("inner_h_border_style", "dashed");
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
});
