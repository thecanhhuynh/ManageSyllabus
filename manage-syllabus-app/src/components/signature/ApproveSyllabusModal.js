import React, {useEffect, useRef, useState} from "react";
import {Button, Checkbox, Modal, message} from "antd";
import {
  DeleteOutlined,
  EditOutlined,
  UserOutlined,
} from "@ant-design/icons";
import SignatureService from "../../services/signatureService";
import {resolveMediaUrl} from "../../utils/mediaUtils";

const PEN_OPTIONS = [
  {value: "#002b80", label: "Xanh"},
  {value: "#000000", label: "Đen"},
];

const MODE_OPTIONS = [
  {key: "draw", label: "Tự ký", icon: <EditOutlined />},
  {key: "saved", label: "Chữ ký đã lưu", icon: <UserOutlined />},
];

const getPointerCoords = (canvas, event) => {
  if (!canvas) return {x: 0, y: 0};
  const rect = canvas.getBoundingClientRect();
  const point = event.touches ? event.touches[0] : event;
  return {x: point.clientX - rect.left, y: point.clientY - rect.top};
};

const SavedSignaturePane = ({leaderSignature, onSwitchToDraw}) => {
  if (!leaderSignature) {
    return (
      <div className="text-center py-6 px-4 rounded-[10px] border border-dashed border-[#cbd5e1] bg-[#f8fafc] text-[13px] text-[#6b7280]">
        <div>Chưa có chữ ký đã lưu trong hồ sơ.</div>
        <Button type="link" size="small" onClick={onSwitchToDraw} className="mt-1">
          Chuyển sang Tự ký
        </Button>
      </div>
    );
  }

  return (
    <div className="text-center p-4 rounded-[10px] border-[1.5px] border-dashed border-[#16a34a] bg-[#f0fdf4]">
      <div className="text-[12px] text-[#16a34a] font-semibold mb-2">
        Chữ ký hiện tại
      </div>
      <img
        src={resolveMediaUrl(leaderSignature)}
        alt="Chữ ký đã lưu"
        className="max-h-[75px] max-w-full object-contain mx-auto"
      />
    </div>
  );
};

const DrawSignaturePane = ({
  canvasRef,
  penColor,
  onPenColorChange,
  onClear,
  onStart,
  onMove,
  onEnd,
  saveAsDefault,
  onSaveAsDefaultChange,
}) => (
  <div>
    <div className="flex items-center justify-between gap-2 mb-2">
      <div className="flex items-center gap-2">
        <span className="text-[12px] text-[#6b7280]">Màu mực:</span>
        {PEN_OPTIONS.map((opt) => (
          <button
            key={opt.value}
            type="button"
            onClick={() => onPenColorChange(opt.value)}
            className={`px-2.5 py-0.5 text-[12px] rounded-[6px] cursor-pointer ${
              penColor === opt.value
                ? "bg-[#1890ff] text-white font-semibold border border-[#1890ff]"
                : "bg-white text-[#374151] border border-[#e2e8f0]"
            }`}
          >
            {opt.label}
          </button>
        ))}
      </div>
      <Button
        size="small"
        icon={<DeleteOutlined />}
        onClick={onClear}
        className="rounded-[6px] text-[12px]"
      >
        Xóa nét
      </Button>
    </div>
    <div
      className="border border-dashed border-[#cbd5e1] rounded-[10px] bg-[#f8fafc] text-center"
      style={{touchAction: "none"}}
    >
      <canvas
        ref={canvasRef}
        data-testid="approve-signature-canvas"
        width={440}
        height={160}
        onMouseDown={onStart}
        onMouseMove={onMove}
        onMouseUp={onEnd}
        onMouseLeave={onEnd}
        onTouchStart={onStart}
        onTouchMove={onMove}
        onTouchEnd={onEnd}
        style={{cursor: "crosshair", display: "block", margin: "0 auto"}}
      />
    </div>
    <div className="mt-2.5">
      <Checkbox
        checked={saveAsDefault}
        onChange={(e) => onSaveAsDefaultChange(e.target.checked)}
      >
        <span className="text-[12px] text-[#4b5563]">
          Lưu làm chữ ký mặc định
        </span>
      </Checkbox>
    </div>
  </div>
);

const ApproveSyllabusModal = ({
  open,
  onCancel,
  onConfirm,
  confirmLoading,
  syllabusData,
  leaderSignature,
}) => {
  const [signMode, setSignMode] = useState("saved");
  const [penColor, setPenColor] = useState("#002b80");
  const [hasDrawn, setHasDrawn] = useState(false);
  const [saveAsDefault, setSaveAsDefault] = useState(false);
  const canvasRef = useRef(null);
  const isDrawingRef = useRef(false);

  const clearCanvas = () => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (ctx) ctx.clearRect(0, 0, canvas.width, canvas.height);
    setHasDrawn(false);
  };

  useEffect(() => {
    if (!open) return;
    setSignMode(leaderSignature ? "saved" : "draw");
    setSaveAsDefault(false);
    setHasDrawn(false);
    clearCanvas();
  }, [open, leaderSignature]);

  const handleStartDraw = (event) => {
    const canvas = canvasRef.current;
    const ctx = canvas?.getContext("2d");
    if (!ctx) return;
    const {x, y} = getPointerCoords(canvas, event);
    ctx.beginPath();
    ctx.moveTo(x, y);
    ctx.strokeStyle = penColor;
    ctx.lineWidth = 2.5;
    ctx.lineCap = "round";
    ctx.lineJoin = "round";
    ctx.lineTo(x, y);
    ctx.stroke();
    isDrawingRef.current = true;
    setHasDrawn(true);
  };

  const handleMoveDraw = (event) => {
    if (!isDrawingRef.current) return;
    const canvas = canvasRef.current;
    const ctx = canvas?.getContext("2d");
    if (!ctx) return;
    const {x, y} = getPointerCoords(canvas, event);
    ctx.lineTo(x, y);
    ctx.stroke();
  };

  const handleStopDraw = () => {
    isDrawingRef.current = false;
  };

  const handleSubmit = async () => {
    if (signMode === "saved") {
      onConfirm({signatureImage: null});
      return;
    }
    if (!hasDrawn || !canvasRef.current) {
      message.warning("Vui lòng vẽ chữ ký trước khi phê duyệt.");
      return;
    }
    const drawnData = canvasRef.current.toDataURL("image/png");
    if (saveAsDefault) {
      try {
        await SignatureService.saveUserSignature(drawnData);
      } catch {
      }
    }
    onConfirm({signatureImage: drawnData});
  };

  return (
    <Modal
      title={<span>🛡️ Xác nhận Phê duyệt đề cương đào tạo</span>}
      open={open}
      onCancel={onCancel}
      onOk={handleSubmit}
      okText="Xác nhận phê duyệt"
      cancelText="Đóng"
      confirmLoading={confirmLoading}
      width={520}
    >
      <div className="py-2" style={{lineHeight: 1.7}}>
        <div className="mb-1.5">
          <strong>Tên đề cương:</strong> {syllabusData?.name}
        </div>
        <div className="mb-3">
          <strong>Khoa:</strong> {syllabusData?.faculty_name} |{" "}
          <strong>Giảng viên:</strong> {syllabusData?.lecturer_name}
        </div>

        <div className="grid grid-cols-2 gap-2 mb-3">
          {MODE_OPTIONS.map((opt) => {
            const isSelected = signMode === opt.key;
            return (
              <button
                key={opt.key}
                type="button"
                onClick={() => setSignMode(opt.key)}
                className={`py-2 px-3 text-[13px] rounded-[8px] flex items-center justify-center gap-1.5 cursor-pointer transition-colors ${
                  isSelected
                    ? "bg-[#1890ff] text-white font-semibold border border-[#1890ff]"
                    : "bg-white text-[#374151] font-medium border border-[#d1d5db] hover:border-[#1890ff] hover:text-[#1890ff]"
                }`}
              >
                {opt.icon}
                <span>{opt.label}</span>
              </button>
            );
          })}
        </div>

        {signMode === "draw" ? (
          <DrawSignaturePane
            canvasRef={canvasRef}
            penColor={penColor}
            onPenColorChange={setPenColor}
            onClear={clearCanvas}
            onStart={handleStartDraw}
            onMove={handleMoveDraw}
            onEnd={handleStopDraw}
            saveAsDefault={saveAsDefault}
            onSaveAsDefaultChange={setSaveAsDefault}
          />
        ) : (
          <SavedSignaturePane
            leaderSignature={leaderSignature}
            onSwitchToDraw={() => setSignMode("draw")}
          />
        )}
      </div>
    </Modal>
  );
};

export default ApproveSyllabusModal;
