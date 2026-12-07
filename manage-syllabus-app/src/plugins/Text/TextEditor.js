import React from "react";
import {Form, Input} from "antd";
import UpdateRequireWrapper from "../../components/wrapper/UpdateRequireWrapper";
import {useSyllabusStore} from "../../store/useSyllabusStore";
import {cleanWhitespace} from "../../utils/stringUtils";
const {TextArea} = Input;

const TextEditor = ({item, basePath}) => {
  const textPath = [...basePath, "content"];
  const inputStyle = {borderRadius: 8, fontSize: 14};
  const content = useSyllabusStore(
    (state) => state.localBlocks[item.code]?.data?.content ?? "",
  );
  const requiresUpdate = useSyllabusStore(
    (state) => Boolean(state.localBlocks[item.code]?.data?.requires_update ?? item.requires_update),
  );

  const updateLocalBlock = useSyllabusStore((state) => state.updateLocalBlock);
  const handleChange = (e) => {
    updateLocalBlock(item.code, {content: e.target.value});
  };

  const handleBlur = (e) => {
    const cleaned = cleanWhitespace(e.target.value);
    updateLocalBlock(item.code, {content: cleaned});
  };
  const renderFormItem = () => {
    if (item.display_mode === "readonly") {
      return (
        <Form.Item
          name={textPath}
          style={{marginBottom: 0}}
        >
          <Input
            readOnly
            className="bg-[#f8fafc] border border-[#e2e8f0] rounded-lg px-3 py-2 font-medium text-[#4b5563] text-sm"
          />
        </Form.Item>
      );
    }

    return (
      <Form.Item
        name={textPath}
        style={{marginBottom: 0}}
      >
        <TextArea
          autoSize={{minRows: 1, maxRows: 1000}}
          style={inputStyle}
          required
          value={content}
          onChange={(e) => handleChange(e, true)}
          onBlur={(e) => handleBlur(e, true)}
        />
      </Form.Item>
    );
  };

  return (
    <UpdateRequireWrapper isRequired={requiresUpdate}>
      {renderFormItem()}
    </UpdateRequireWrapper>
  );
};

export default TextEditor;
