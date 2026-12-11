import { createContext, useContext, useMemo } from "react";

export const MyUserContext = createContext([null, () => {}]);

const HOME_ROUTE_BY_ROLE = {
  admin: "/admin",
  specialist: "/specialist",
};

/**
 * Hook tập trung thông tin người dùng hiện tại cùng các cờ phân quyền dùng chung toàn ứng dụng.
 */
export const useAuth = () => {
  const ctx = useContext(MyUserContext);
  const [user, dispatch] = Array.isArray(ctx) ? ctx : [null, () => {}];

  return useMemo(() => {
    const isAdmin = Boolean(
      user?.is_superuser || user?.user_role === "admin",
    );
    const isSpecialist = user?.user_role === "specialist";
    const isFacultyLeader = Boolean(
      user?.lecturer?.is_leader || isAdmin,
    );
    const homeRoute = HOME_ROUTE_BY_ROLE[user?.user_role] || "/";

    return {
      user,
      dispatch,
      isAdmin,
      isSpecialist,
      isFacultyLeader,
      homeRoute,
    };
  }, [user, dispatch]);
};
