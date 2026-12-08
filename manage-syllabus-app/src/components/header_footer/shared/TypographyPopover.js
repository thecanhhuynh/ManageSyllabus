import React from "react";
import { Popover, Button, Tooltip } from "antd";
import { BgColorsOutlined } from "@ant-design/icons";
import { StyleControls } from "../../block_styler";

export const TypographyPopover = ({
  title = "Định dạng",
  style = {},
  defaultStyle = {},
  onUpdate,
  showSpacing = false,
  size = "small",
  buttonTitle = "Chỉnh định dạng",
}) => (
  <Popover
    trigger="click"
    placement="bottomRight"
    title={title}
    content={
      <div className="w-80 p-1">
        <StyleControls
          style={style}
          defaultStyle={defaultStyle}
          onUpdate={onUpdate}
          showSpacing={showSpacing}
        />
      </div>
    }
  >
    <Tooltip title={buttonTitle}>
      <Button size={size} icon={<BgColorsOutlined />} />
    </Tooltip>
  </Popover>
);

export default TypographyPopover;
