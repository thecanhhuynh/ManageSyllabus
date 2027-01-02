import React from "react";
import { Space, Typography } from "antd";
import { WarningAlert } from "../common";
import { getPlugin } from "../../plugins/Registry";

const { Text } = Typography;

export const SubSectionRenderer = ({ item, basePath, readOnly = false }) => {
  const Plugin = getPlugin(item.type, item.code);
  const TargetComponent = Plugin ? Plugin.Editor : null;

  if (!TargetComponent) {
    return (
      <WarningAlert
        message="Cấu hình mục nhập liệu không hợp lệ"
        description={
          <Space direction="vertical" size={0}>
            <Text>
              Loại mục: <Text code>{item.type}</Text>
            </Text>
            <Text>
              Mã mục: <Text code>{item.code}</Text>
            </Text>
          </Space>
        }
        className="mb-4"
      />
    );
  }

  return <TargetComponent item={item} basePath={basePath} readOnly={readOnly} />;
};

export default SubSectionRenderer;
