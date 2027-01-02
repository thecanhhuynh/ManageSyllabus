import { authApis } from "../../config/Apis";

const resolveDetailUrl = (listEndpoint, detailEndpoint, id) => {
  if (typeof detailEndpoint === "function") {
    return detailEndpoint(id);
  }
  const normalizedBase = listEndpoint.endsWith("/")
    ? listEndpoint
    : `${listEndpoint}/`;
  return `${normalizedBase}${id}/`;
};

const buildQueryString = (page, query, extraParams = {}) => {
  const params = new URLSearchParams();
  params.set("page", String(page));
  const trimmedQuery = String(query || "").trim();
  if (trimmedQuery) {
    params.set("q", trimmedQuery);
  }
  Object.entries(extraParams || {}).forEach(([key, val]) => {
    if (val !== undefined && val !== null && val !== "") {
      params.set(key, String(val));
    }
  });
  return params.toString();
};

export const createCrudService = ({ listEndpoint, detailEndpoint }) => ({
  list: async (page = 1, query = "", extraParams = {}) => {
    const qs = buildQueryString(page, query, extraParams);
    const res = await authApis().get(`${listEndpoint}?${qs}`);
    const data = res.data;
    const items = data?.results || data || [];
    const total = data?.count ?? (Array.isArray(items) ? items.length : 0);
    return { items: Array.isArray(items) ? items : [], total };
  },

  create: async (payload) => {
    const res = await authApis().post(listEndpoint, payload);
    return res.data;
  },

  update: async (id, payload) => {
    const url = resolveDetailUrl(listEndpoint, detailEndpoint, id);
    const res = await authApis().patch(url, payload);
    return res.data;
  },

  remove: async (id) => {
    const url = resolveDetailUrl(listEndpoint, detailEndpoint, id);
    await authApis().delete(url);
  },
});

export default createCrudService;
