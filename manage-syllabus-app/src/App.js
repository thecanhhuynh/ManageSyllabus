import {BrowserRouter, Outlet, Route, Routes} from "react-router-dom";
import MyHeader from "./components/layout/AppHeader";
import MyFooter from "./components/layout/AppFooter";
import Home from "./screens/Home/Home";
import "bootstrap/dist/css/bootstrap.min.css";
import {ConfigProvider} from "antd";
import Login from "./screens/User/Login";
import Register from "./screens/User/Register";
import {useEffect, useReducer, useState} from "react";
import MyUserReducer from "./reducers/MyUserReducer";
import {
  MySelectionDataContext,
  MyUserContext,
} from "./config/contexts/MyContext";
import cookies from "react-cookies";
import User from "./screens/User/User";
import SyllabusEdit from "./screens/syllabus/SyllabusEdit";
import FacultyApprovals from "./screens/Faculty/FacultyApprovals";
import {authApis, endpoints} from "./config/Apis";
import FacultyManagement from "./screens/admin/FacultyManagement";
import AdminRoutes from "./screens/admin/AdminRoutes";
import SubjectManagement from "./screens/admin/SubjectManagement";
import MySpinner from "./components/common/LoadingSpinner";
import AdminManagement from "./screens/admin/AdminManagement";
import UserManagement from "./screens/admin/UserManagement";
import MajorManagement from "./screens/admin/MajorManagement";
import TrainingProgramManagement from "./screens/admin/TrainingProgramManagement";
import SyllabusesProgram from "./screens/admin/SyllabusesProgram";
import ProgrammeLearningOutcomeManagement from "./screens/admin/ProgrammeLearningOutcomeManagement";
import SpecialistRoutes from "./screens/Specialist/SpecialistRoutes";
import TemplateManagement from "./screens/Specialist/TemplateManagement";
import SpecialistManagement from "./screens/Specialist/SpecialistManagement";
import TemplateBuilder from "./screens/Specialist/TemplateBuilder";
import AttributeGroupManagement from "./screens/admin/AttributeGroupManagement";
/**
 * Component gốc của ứng dụng, quản lý tự động đăng nhập, tải dữ liệu danh mục
 * dùng chung và cấu hình toàn bộ tuyến đường (routes).
 */
const App = () => {
  const [user, dispatch] = useReducer(MyUserReducer, null);
  const [selectionDictionary, setSelectionDictionary] = useState({});
  const [isDictLoading, setIsDictLoading] = useState(true);
  const [authLoading, setAuthLoading] = useState(true);

  /**
   * Tự động khôi phục phiên người dùng từ cookie token khi khởi chạy ứng dụng.
   */
  const autoLogin = async () => {
    const token = cookies.load("token");
    if (token) {
      try {
        let res = await authApis(token).get(endpoints["profile"]);
        dispatch({
          type: "login",
          payload: res.data,
        });
      } catch (error) {
        console.error("Tự động đăng nhập thất bại:", error);
      }
    }
    setAuthLoading(false);
  };

  /**
   * Tải danh sách nhóm thuộc tính dùng chung và chuyển đổi thành từ điển
   * lựa chọn theo mã nhóm cho MySelectionDataContext.
   */
  const fetchMasterData = async () => {
    try {
      setIsDictLoading(true);
      const token = cookies.load("token");
      if (!token) return;
      const res = await authApis().get(endpoints["attribute-groups"]);
      const rawApiData = res.data;
      const dictionary = rawApiData.reduce((acc, group) => {
        acc[group.id] = group.attribute_values.map((val) => ({
          label: val.name_value,
          value: val.id,
        }));
        return acc;
      }, {});
      setSelectionDictionary(dictionary);
    } catch (error) {
      console.log(error);
    } finally {
      setIsDictLoading(false);
    }
  };
  useEffect(() => {
    if (user) {
      fetchMasterData();
    }
  }, [user]);

  useEffect(() => {
    autoLogin();
  }, []);

  if (authLoading) {
    return <MySpinner />;
  }
  return (
    <ConfigProvider
      theme={{
        token: {
          colorPrimary: "#1890ff",
          colorSuccess: "#16a34a",
          colorWarning: "#d97706",
          colorError: "#ef4444",
          borderRadius: 8,
          fontFamily:
            "'Roboto', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif",
        },
        components: {
          Tooltip: {
            colorBgSpotlight: "#ffffff",
            colorTextLightSolid: "#1f2937",
            borderRadius: 6,
            fontSize: 12,
          },
        },
      }}
    >
      <MyUserContext.Provider value={[user, dispatch]}>
        <MySelectionDataContext.Provider
          value={{selectionDictionary, isDictLoading}}
        >
          <BrowserRouter>
            <div
              style={{
                display: "flex",
                flexDirection: "column",
                minHeight: "100vh",
              }}
            >
              <MyHeader />
              <div
                style={{flex: 1, padding: "28px 0", backgroundColor: "#f8fafc"}}
              >
                <div
                  style={{
                    maxWidth: 1600,
                    width: "100%",
                    margin: "0 auto",
                    padding: "0 32px",
                  }}
                >
                  <Routes>
                    <Route path="/login" element={<Login />} />
                    <Route path="/register" element={<Register />} />
                    <Route path="/profile" element={<User />} />
                    <Route path="/approvals" element={<FacultyApprovals />} />
                    <Route path="/" element={<Home />} />
                    <Route
                      path="/syllabuses/:syllabusId"
                      element={<SyllabusEdit />}
                    />
                    <Route
                      path="/admin"
                      element={
                        <AdminRoutes>
                          <Outlet />
                        </AdminRoutes>
                      }
                    >
                      <Route index element={<AdminManagement />} />

                      <Route path="faculties" element={<FacultyManagement />} />
                      <Route path="subjects" element={<SubjectManagement />} />
                      <Route path="majors" element={<MajorManagement />} />
                      <Route path="users" element={<UserManagement />} />

                      <Route path="training-programs">
                        <Route index element={<TrainingProgramManagement />} />
                        <Route
                          path=":programId/syllabuses"
                          element={<SyllabusesProgram />}
                        />
                      </Route>
                      <Route
                        path="programs-learning-outcomes"
                        element={<ProgrammeLearningOutcomeManagement />}
                      />
                      <Route
                        path="attribute-groups"
                        element={<AttributeGroupManagement />}
                      />
                    </Route>
                    <Route
                      path="/specialist"
                      element={
                        <SpecialistRoutes>
                          <Outlet />
                        </SpecialistRoutes>
                      }
                    >
                      <Route index element={<SpecialistManagement />} />
                      <Route
                        path="templates"
                        element={<TemplateManagement />}
                      />
                      <Route
                        path="attribute-groups"
                        element={<AttributeGroupManagement />}
                      />
                      <Route
                        path="templates/:id/builder"
                        element={<TemplateBuilder />}
                      />
                      <Route
                        path="templates/:id/style-editor"
                        element={<TemplateBuilder />}
                      />
                    </Route>
                  </Routes>
                </div>
              </div>
              <MyFooter />
            </div>
          </BrowserRouter>
        </MySelectionDataContext.Provider>
      </MyUserContext.Provider>
    </ConfigProvider>
  );
};

export default App;
