import React, { forwardRef } from "react";
import { Input } from "antd";
import { cleanWhitespace } from "../../utils/stringUtils";

const { TextArea, Search, Password } = Input;

// Helper dùng chung: chỉ trim() 2 đầu khi rời khỏi ô nhập liệu (onBlur),
// không can thiệp chuỗi trong lúc người dùng đang gõ (onChange).
const createTrimBlurHandler = (autoTrim, onChange, onBlur) => (e) => {
  if (!autoTrim || typeof e?.target?.value !== "string") {
    onBlur?.(e);
    return;
  }
  const raw = e.target.value;
  const trimmed = cleanWhitespace(raw);
  if (trimmed !== raw) {
    e.target.value = trimmed;
    onChange?.(e);
  }
  onBlur?.(e);
};

export const CleanInput = forwardRef(
  ({ onChange, onBlur, value, autoTrim = true, multiline, ...props }, ref) => (
    <Input
      ref={ref}
      value={value}
      onChange={onChange}
      onBlur={createTrimBlurHandler(autoTrim, onChange, onBlur)}
      {...props}
    />
  )
);

CleanInput.displayName = "CleanInput";

CleanInput.TextArea = forwardRef(
  ({ onChange, onBlur, value, autoTrim = true, ...props }, ref) => (
    <TextArea
      ref={ref}
      value={value}
      onChange={onChange}
      onBlur={createTrimBlurHandler(autoTrim, onChange, onBlur)}
      {...props}
    />
  )
);

CleanInput.TextArea.displayName = "CleanInput.TextArea";

CleanInput.Search = forwardRef(
  ({ onChange, onBlur, onSearch, value, autoTrim = true, ...props }, ref) => {
    const handleSearch = (val, event, info) => {
      onSearch?.(autoTrim ? cleanWhitespace(val) : val, event, info);
    };

    return (
      <Search
        ref={ref}
        value={value}
        onChange={onChange}
        onBlur={createTrimBlurHandler(autoTrim, onChange, onBlur)}
        onSearch={handleSearch}
        {...props}
      />
    );
  }
);

CleanInput.Search.displayName = "CleanInput.Search";

CleanInput.Password = forwardRef((props, ref) => (
  <Password ref={ref} {...props} />
));

CleanInput.Password.displayName = "CleanInput.Password";

export default CleanInput;
