import { authApis, endpoints } from "../config/Apis";

const TeachingActivityService = {
  getScheduleGroups: async () => {
    const res = await authApis().get(endpoints["schedule-groups"]);
    return Array.isArray(res.data) ? res.data : res.data?.results || [];
  },

  createScheduleGroup: async (name) => {
    const res = await authApis().post(endpoints["schedule-groups"], {
      name: name.trim(),
    });
    return res.data;
  },
};

export default TeachingActivityService;
