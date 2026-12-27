import {authApis, endpoints} from "../config/Apis";

export const AppServices = {
  getReqTypes: () => authApis().get(endpoints["type-requirements"]),

  getPLOs: (params) =>
    authApis().get(endpoints["programme-learning-outcomes"], {params}),
};
