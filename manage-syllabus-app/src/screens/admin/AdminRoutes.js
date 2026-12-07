import {useContext} from "react";
import {Navigate} from "react-router-dom";
import {MyUserContext} from "../../config/contexts/MyContext";
import AdminLayout from "../../components/layout/AdminLayout";

const AdminRoutes = ({children}) => {
  const [user] = useContext(MyUserContext);
  if (!user) {
    return <Navigate to="/login" replace />;
  }

  if (user.user_role !== "admin") {
    return <Navigate to="/" replace />;
  }

  return <AdminLayout>{children}</AdminLayout>;
};

export default AdminRoutes;
