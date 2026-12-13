import React from "react";
import {WarningAlert} from "../common";

const UpdateRequireWrapper = ({isRequired, children}) => {
  if (!isRequired) {
    return children;
  }

  return (
    <div className="flex flex-col gap-2">
      <WarningAlert
        compact
        message="Mục mới • Vui lòng bổ sung nội dung và lưu lại"
      />
      <div>{children}</div>
    </div>
  );
};

export default UpdateRequireWrapper;
