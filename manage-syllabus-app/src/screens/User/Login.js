import React, {useContext, useState} from "react";
import {Form, Input, Button, Typography, message, Divider} from "antd";
import {UserOutlined, LockOutlined, BookOutlined} from "@ant-design/icons";
import {useNavigate, Link, useSearchParams} from "react-router-dom";
import cookies from "react-cookies";
import Apis, {
  authApis,
  endpoints,
  CLIENT_ID,
  CLIENT_SECRET,
} from "../../config/Apis";
import {MyUserContext} from "../../config/contexts/MyContext";
import CleanInput from "../../components/common/CleanInput";
import {cleanWhitespace} from "../../utils/stringUtils";

const {Title} = Typography;

/**
 * Trang đăng nhập hệ thống quản lý đề cương bằng OAuth2 password grant và điều hướng theo vai trò.
 */
const Login = () => {
  const [loading, setLoading] = useState(false);
  const [, dispatch] = useContext(MyUserContext);
  const nav = useNavigate();
  const [params] = useSearchParams();
  const [form] = Form.useForm();

  /**
   * Chuẩn hóa và kiểm tra hợp lệ tên đăng nhập, mật khẩu trước khi gửi yêu cầu đăng nhập.
   * @param {{username?: string, password?: string}} values - Giá trị người dùng nhập.
   * @returns {{isValid: boolean, errors: object, cleanData: object}} Kết quả kiểm tra và dữ liệu đã chuẩn hóa.
   */
  const validateLoginForm = (values) => {
    const errors = {};
    const cleanData = {};

    const username = values?.username || "";
    cleanData.username = cleanWhitespace(username);

    if (!cleanData.username) {
      errors.username = "Tên đăng nhập không được để trống!";
    } else if (cleanData.username.length < 3) {
      errors.username = "Tên đăng nhập phải có ít nhất 3 ký tự!";
    } else if (cleanData.username.length > 50) {
      errors.username = "Tên đăng nhập không được vượt quá 50 ký tự!";
    }

    const password = values?.password || "";
    cleanData.password = password;

    if (!cleanData.password) {
      errors.password = "Mật khẩu không được để trống!";
    } else if (cleanData.password.length < 3) {
      errors.password = "Mật khẩu phải có ít nhất 3 ký tự!";
    }

    return {
      isValid: Object.keys(errors).length === 0,
      errors,
      cleanData,
    };
  };

  /**
   * Xử lý đăng nhập, lưu token vào cookie, tải hồ sơ người dùng và điều hướng sang trang phù hợp.
   * @param {object} values - Dữ liệu biểu mẫu đăng nhập.
   */
  const handleLogin = async (values) => {
    const {isValid, errors, cleanData} = validateLoginForm(values);

    if (!isValid) {
      const firstError = Object.values(errors)[0];
      message.error(firstError);
      return;
    }
    try {
      setLoading(true);
      const payload = new URLSearchParams({
        grant_type: "password",
        username: cleanData.username,
        password: cleanData.password,
        client_id: CLIENT_ID,
        client_secret: CLIENT_SECRET,
      });

      const res = await Apis.post(endpoints["login"], payload, {
        headers: {
          "Content-Type": "application/x-www-form-urlencoded",
        },
      });

      cookies.save("token", res.data.access_token, {path: "/"});
      cookies.save("refresh_token", res.data.refresh_token, {path: "/"});
      cookies.remove("refreshToken", {path: "/"});
      const user = await authApis().get(endpoints["profile"]);
      console.log(user);
      dispatch({
        type: "login",
        payload: user.data,
      });

      message.success("Đăng nhập thành công!");
      const next = params.get("next");

      const roleRoutes = {
        admin: "/admin",
        specialist: "/specialist",
      };

      nav(next || roleRoutes[user.data.user_role] || "/");
    } catch (error) {
      console.error(error);
      message.error("Tên đăng nhập hoặc mật khẩu không chính xác!");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-[78vh] flex items-center justify-center px-4 py-6">
      <div className="w-full max-w-[920px] grid grid-cols-1 lg:grid-cols-12 bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden">
        <div
          className="hidden lg:flex lg:col-span-5 flex-col justify-center p-10 text-white"
          style={{background: "#1890ff"}}
        >
          <div className="w-12 h-12 rounded-xl bg-white/20 flex items-center justify-center mb-5">
            <BookOutlined style={{color: "#ffffff", fontSize: 24}} />
          </div>
          <h2 className="text-2xl font-bold text-white m-0 mb-3">
            ManageSyllabus HCMOU
          </h2>
          <p className="text-sm text-blue-50 leading-relaxed m-0">
            Hệ thống thiết kế biểu mẫu, biên soạn, phê duyệt và xuất file DOCX đề cương môn học chuẩn Đại học Mở TP.HCM.
          </p>
        </div>

        <div className="lg:col-span-7 p-8 sm:p-10">
          <div className="flex flex-col items-center lg:items-start mb-6 text-center lg:text-left">
            <div
              className="lg:hidden"
              style={{
                width: 48,
                height: 48,
                borderRadius: 12,
                background: "#1890ff",
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
                marginBottom: 12,
              }}
            >
              <BookOutlined style={{color: "#ffffff", fontSize: 22}} />
            </div>
            <Title
              level={3}
              style={{
                margin: 0,
                fontWeight: 700,
                color: "#1f2937",
                fontSize: 22,
              }}
            >
              Đăng nhập hệ thống
            </Title>
            <span className="text-xs text-gray-500 mt-1">
              Sử dụng tài khoản Giảng viên, Chuyên viên hoặc Admin
            </span>
          </div>

          <Form
            form={form}
            layout="vertical"
            size="large"
            onFinish={handleLogin}
            requiredMark={true}
          >
            <Form.Item
              name="username"
              label={
                <span
                  style={{
                    fontSize: 11,
                    fontWeight: 600,
                    color: "#6b7280",
                    letterSpacing: "0.5px",
                  }}
                >
                  USERNAME
                </span>
              }
              rules={[
                {required: true, message: "Vui lòng nhập tên đăng nhập!"},
                {min: 3, message: "Tên đăng nhập phải có ít nhất 3 ký tự!"},
                {
                  validator: (_, value) =>
                    value && value.trim() === ""
                      ? Promise.reject(
                          new Error(
                            "Tên đăng nhập không được chỉ chứa khoảng trắng!",
                          ),
                        )
                      : Promise.resolve(),
                },
              ]}
              style={{marginBottom: 20}}
            >
              <CleanInput
                prefix={
                  <UserOutlined style={{color: "#9ca3af", marginRight: 8}} />
                }
                placeholder="Enter your username"
                style={{borderRadius: 8, fontSize: 14}}
              />
            </Form.Item>

            <Form.Item
              name="password"
              label={
                <span
                  style={{
                    fontSize: 11,
                    fontWeight: 600,
                    color: "#6b7280",
                    letterSpacing: "0.5px",
                  }}
                >
                  PASSWORD
                </span>
              }
              rules={[
                {required: true, message: "Vui lòng nhập mật khẩu!"},
                {min: 3, message: "Mật khẩu phải có ít nhất 3 ký tự!"},
              ]}
              style={{marginBottom: 24}}
            >
              <Input.Password
                prefix={
                  <LockOutlined style={{color: "#9ca3af", marginRight: 8}} />
                }
                placeholder="••••••••"
                style={{borderRadius: 8, fontSize: 14}}
              />
            </Form.Item>

            <Form.Item style={{marginBottom: 0}}>
              <Button
                type="primary"
                htmlType="submit"
                block
                loading={loading}
                style={{
                  fontWeight: 600,
                  height: 42,
                  borderRadius: 8,
                  fontSize: 14,
                  backgroundColor: "#1677ff",
                  boxShadow: "none",
                }}
              >
                Đăng nhập
              </Button>
            </Form.Item>
          </Form>

          <Divider style={{margin: "24px 0 20px 0", borderColor: "#f3f4f6"}} />

          <div className="flex flex-col items-center gap-3">
            <Link
              to="/register"
              style={{color: "#1890ff", fontSize: 13, fontWeight: 500}}
              className="hover:text-blue-700 transition-colors"
            >
              Chưa có tài khoản? Đăng ký ngay
            </Link>
          </div>
        </div>
      </div>
    </div>
  );
};

export default Login;
