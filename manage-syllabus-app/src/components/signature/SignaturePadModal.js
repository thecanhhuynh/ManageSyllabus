import React, {useRef, useState, useEffect} from "react";
import {
  Modal,
  Button,
  Space,
  message,
  Checkbox,
  Spin,
  Upload,
} from "antd";
import {
  EditOutlined,
  UploadOutlined,
  UserOutlined,
  DeleteOutlined,
} from "@ant-design/icons";
import SignatureService from "../../services/signatureService";
import {resolveMediaUrl} from "../../utils/mediaUtils";

/**
 * Hộp thoại ký số hỗ trợ vẽ chữ ký trực tiếp trên canvas, tải ảnh chữ ký lên
 * hoặc chọn chữ ký mẫu đã lưu trong hồ sơ cá nhân.
 */
const SignaturePadModal = ({
  visible,
  onCancel,
  onConfirm,
  roleTitle = "Ký duyệt",
  mode = "sign",
}) => {
  const [activeTab, setActiveTab] = useState("draw");
  const [penColor, setPenColor] = useState("#002b80");
  const [hasDrawn, setHasDrawn] = useState(false);
  const [uploadedImage, setUploadedImage] = useState(null);
  const [savedProfileSig, setSavedProfileSig] = useState(null);
  const [loadingProfile, setLoadingProfile] = useState(false);
  const [profileImgError, setProfileImgError] = useState(false);
  const [agreed, setAgreed] = useState(true);
  const [saveAsProfile, setSaveAsProfile] = useState(false);

  const canvasRef = useRef(null);
  const isDrawing = useRef(false);

  useEffect(() => {
    if (!visible) return;
    setHasDrawn(false);
    setUploadedImage(null);
    clearCanvas();
    if (mode !== "profile") {
      fetchProfileSignature();
    }
  }, [visible, mode]);

  const fetchProfileSignature = async () => {
    try {
      setLoadingProfile(true);
      setProfileImgError(false);
      const data = await SignatureService.getUserSignature();
      if (data?.signature_url) {
        setSavedProfileSig(data.signature_url);
      }
    } catch {
      // Ignore if no saved signature
    } finally {
      setLoadingProfile(false);
    }
  };

  const getCoordinates = (e) => {
    const canvas = canvasRef.current;
    if (!canvas) return {x: 0, y: 0};
    const rect = canvas.getBoundingClientRect();
    const clientX = e.touches ? e.touches[0].clientX : e.clientX;
    const clientY = e.touches ? e.touches[0].clientY : e.clientY;
    return {
      x: clientX - rect.left,
      y: clientY - rect.top,
    };
  };

  const startDrawing = (e) => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    const {x, y} = getCoordinates(e);
    ctx.beginPath();
    ctx.moveTo(x, y);
    ctx.strokeStyle = penColor;
    ctx.lineWidth = 2.5;
    ctx.lineCap = "round";
    ctx.lineJoin = "round";
    ctx.lineTo(x, y);
    ctx.stroke();
    isDrawing.current = true;
    setHasDrawn(true);
  };

  const draw = (e) => {
    if (!isDrawing.current) return;
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    const {x, y} = getCoordinates(e);
    ctx.lineTo(x, y);
    ctx.stroke();
  };

  const stopDrawing = () => {
    isDrawing.current = false;
  };

  const clearCanvas = () => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    setHasDrawn(false);
  };

  /**
   * Kiểm tra định dạng PNG/JPG, giới hạn dung lượng 2MB và đọc tệp ảnh chữ ký sang Data URL.
   */
  const handleFileProcess = (file) => {
    if (!file) return;
    const isImage =
      file.type === "image/png" ||
      file.type === "image/jpeg" ||
      file.type === "image/jpg";
    if (!isImage) {
      message.error("Vui lòng chọn tệp ảnh định dạng PNG hoặc JPG!");
      return;
    }
    const isLt2M = file.size / 1024 / 1024 <= 2;
    if (!isLt2M) {
      message.error("Kích thước file ảnh chữ ký tối đa là 2MB!");
      return;
    }
    const reader = new FileReader();
    reader.onload = (uploadEvent) => {
      setUploadedImage(uploadEvent.target.result);
    };
    reader.readAsDataURL(file);
  };

  /**
   * Xác thực điều kiện cam kết và dữ liệu chữ ký theo tab đang chọn,
   * tùy chọn lưu làm chữ ký mẫu cá nhân rồi trả dữ liệu chữ ký qua onConfirm.
   */
  const handleOk = async () => {
    if (!agreed) {
      message.warning("Vui lòng xác nhận cam kết trước khi ký.");
      return;
    }
    let sigData = null;
    if (activeTab === "draw") {
      if (!hasDrawn) {
        message.warning("Vui lòng vẽ chữ ký của bạn lên khung.");
        return;
      }
      sigData = canvasRef.current.toDataURL("image/png");
    } else if (activeTab === "upload") {
      if (!uploadedImage) {
        message.warning("Vui lòng chọn ảnh chữ ký.");
        return;
      }
      sigData = uploadedImage;
    } else if (activeTab === "profile") {
      if (!savedProfileSig) {
        message.warning("Bạn chưa có chữ ký mẫu cá nhân.");
        return;
      }
      sigData = savedProfileSig;
    }

    if (saveAsProfile && sigData && activeTab !== "profile") {
      try {
        await SignatureService.saveUserSignature(sigData);
      } catch {
        // Non-blocking
      }
    }

    onConfirm(sigData);
  };

  const tabOptions = [
    {key: "draw", label: "Vẽ trực tiếp", icon: <EditOutlined />},
    {key: "upload", label: "Tải ảnh lên", icon: <UploadOutlined />},
    ...(mode !== "profile"
      ? [{key: "profile", label: "Chữ ký cá nhân", icon: <UserOutlined />}]
      : []),
  ];

  const renderActiveContent = () => {
    if (activeTab === "upload") {
      return (
        <div className="py-2">
          {!uploadedImage ? (
            <Upload.Dragger
              accept="image/png,image/jpeg,image/jpg"
              showUploadList={false}
              beforeUpload={(file) => {
                handleFileProcess(file);
                return false;
              }}
              style={{
                padding: "24px 0",
                background: "#f8fafc",
                borderRadius: 10,
                border: "1.5px dashed #cbd5e1",
              }}
            >
              <p className="mb-2">
                <UploadOutlined style={{fontSize: 32, color: "#1890ff"}} />
              </p>
              <p className="text-[14px] font-semibold text-[#1f2937] m-0 mb-1">
                Nhấp chuột hoặc kéo thả ảnh chữ ký vào đây
              </p>
              <p className="text-[12px] text-[#6b7280] m-0">
                Hỗ trợ PNG, JPG tối đa 2MB (tự động tách nền và xén viền)
              </p>
            </Upload.Dragger>
          ) : (
            <div className="text-center">
              <div className="p-4 border border-dashed border-[#16a34a] rounded-[10px] bg-[#f0fdf4] mb-3">
                <img
                  src={uploadedImage}
                  alt="Signature Preview"
                  className="max-h-[130px] max-w-full object-contain mx-auto"
                />
              </div>
              <Space>
                <Upload
                  accept="image/png,image/jpeg,image/jpg"
                  showUploadList={false}
                  beforeUpload={(file) => {
                    handleFileProcess(file);
                    return false;
                  }}
                >
                  <Button icon={<UploadOutlined />} className="h-9 rounded-[8px]">
                    Chọn ảnh khác
                  </Button>
                </Upload>
                <Button
                  danger
                  icon={<DeleteOutlined />}
                  onClick={() => setUploadedImage(null)}
                  className="h-9 rounded-[8px]"
                >
                  Xóa ảnh này
                </Button>
              </Space>
            </div>
          )}
        </div>
      );
    }

    if (activeTab === "profile") {
      return (
        <div className="text-center py-4">
          {loadingProfile ? (
            <Spin description="Đang tải chữ ký mẫu..." />
          ) : savedProfileSig && !profileImgError ? (
            <div className="p-4 border border-dashed border-[#16a34a] rounded-[10px] bg-[#f0fdf4]">
              <img
                src={resolveMediaUrl(savedProfileSig)}
                alt="Profile Sig"
                onError={() => setProfileImgError(true)}
                className="max-h-[120px] max-w-full object-contain mx-auto"
              />
              <div className="text-[#16a34a] text-[13px] mt-2 font-medium">
                Đã tìm thấy mẫu chữ ký trong tài khoản của bạn
              </div>
            </div>
          ) : (
            <div className="text-[#6b7280] text-[13px] py-6 bg-[#f8fafc] rounded-[10px] border border-[#e2e8f0]">
              Bạn chưa lưu chữ ký mẫu trong hồ sơ cá nhân. Vui lòng vẽ hoặc tải ảnh ở hai tab bên cạnh.
            </div>
          )}
        </div>
      );
    }

    return (
      <div>
        <div className="flex items-center justify-between gap-2 mb-2.5">
          <div className="flex items-center gap-2">
            <span className="text-[12px] font-medium text-[#6b7280]">Màu mực:</span>
            {[
              {value: "#002b80", label: "Xanh mực"},
              {value: "#000000", label: "Đen"},
            ].map((opt) => {
              const isSelected = penColor === opt.value;
              return (
                <button
                  key={opt.value}
                  type="button"
                  onClick={() => setPenColor(opt.value)}
                  className={`px-3 py-1 text-[12px] rounded-[6px] transition-colors cursor-pointer select-none ${
                    isSelected
                      ? "bg-[#1890ff] text-white font-semibold border border-[#1890ff]"
                      : "bg-white text-[#374151] font-medium border border-[#e2e8f0] hover:border-[#1890ff] hover:text-[#1890ff]"
                  }`}
                >
                  {opt.label}
                </button>
              );
            })}
          </div>
          <Button
            size="small"
            icon={<DeleteOutlined />}
            onClick={clearCanvas}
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
            width={460}
            height={180}
            onMouseDown={startDrawing}
            onMouseMove={draw}
            onMouseUp={stopDrawing}
            onMouseLeave={stopDrawing}
            onTouchStart={startDrawing}
            onTouchMove={draw}
            onTouchEnd={stopDrawing}
            style={{cursor: "crosshair", display: "block", margin: "0 auto"}}
          />
        </div>
        <div className="text-[#94a3b8] text-[12px] mt-1.5 text-center">
          Ký bằng chuột, touchpad hoặc bút cảm ứng trên khung viền
        </div>
      </div>
    );
  };

  return (
    <Modal
      title={
        <span className="text-[18px] font-bold text-[#1f2937]">
          {roleTitle}
        </span>
      }
      open={visible}
      onCancel={onCancel}
      width={540}
      destroyOnHidden
      footer={
        <div className="flex items-center justify-end gap-2 pt-2">
          <Button onClick={onCancel} className="h-9 px-4 rounded-[8px] font-medium">
            Hủy
          </Button>
          <Button
            type="primary"
            onClick={handleOk}
            className="h-9 px-4 rounded-[8px] font-medium"
          >
            {mode === "profile" ? "Lưu chữ ký" : "Xác nhận ký"}
          </Button>
        </div>
      }
    >
      <div className="flex flex-wrap items-center gap-2 mt-3 mb-4">
        {tabOptions.map((tab) => {
          const isSelected = activeTab === tab.key;
          return (
            <button
              key={tab.key}
              type="button"
              onClick={() => setActiveTab(tab.key)}
              className={`px-3.5 py-1.5 text-[13px] rounded-[8px] transition-colors flex items-center gap-1.5 cursor-pointer select-none ${
                isSelected
                  ? "bg-[#1890ff] text-white font-semibold border border-[#1890ff]"
                  : "bg-white text-[#374151] font-medium border border-[#e2e8f0] hover:border-[#1890ff] hover:text-[#1890ff]"
              }`}
            >
              {tab.icon}
              <span>{tab.label}</span>
            </button>
          );
        })}
      </div>

      {renderActiveContent()}

      <div className="mt-4 pt-3 border-t border-[#e2e8f0] flex flex-col gap-2">
        {mode !== "profile" && activeTab !== "profile" && (
          <Checkbox
            checked={saveAsProfile}
            onChange={(e) => setSaveAsProfile(e.target.checked)}
          >
            Lưu chữ ký này làm mẫu cá nhân cho các lần sau
          </Checkbox>
        )}
        <Checkbox
          checked={agreed}
          onChange={(e) => setAgreed(e.target.checked)}
        >
          <span className="text-[12px] text-[#4b5563]">
            {mode === "profile"
              ? "Tôi xác nhận đây là chữ ký cá nhân hợp lệ của tôi dùng cho việc phê duyệt/ban hành đề cương."
              : "Tôi xác nhận đây là chữ ký hợp lệ của tôi và cam kết chịu trách nhiệm về nội dung đề cương."}
          </span>
        </Checkbox>
      </div>
    </Modal>
  );
};

export default SignaturePadModal;
