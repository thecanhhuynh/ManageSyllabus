FROM node:20-alpine AS builder

WORKDIR /app

COPY package.json yarn.lock ./
RUN --mount=type=cache,target=/usr/local/share/.cache/yarn \
    yarn install --frozen-lockfile --network-timeout 600000 --network-concurrency 4

ARG REACT_APP_BASE_URL=http://localhost:8000
ARG REACT_APP_SPRING_API_URL=http://localhost:8080/api
ARG REACT_APP_CLIENT_ID=ivb9uKsLIPFr5u9kRFSZYAG9xadcbKD9woDUXn3O
ARG REACT_APP_CLIENT_SECRET=e3V5YCrisUHseVSgS5qkEjoGev7VDq3xGI2uVnQHENjWXAhthk7pTUdEYl8iUJLtghJRExGnnr9IxIzueo2yh6rm4opZ2BHVdPpOgiwhiNckBL7YWyLFHhKwOwUN9TUm
ARG REACT_APP_ONLYOFFICE_URL=http://localhost:8082/
ARG GENERATE_SOURCEMAP=false

ENV REACT_APP_BASE_URL=$REACT_APP_BASE_URL \
    REACT_APP_SPRING_API_URL=$REACT_APP_SPRING_API_URL \
    REACT_APP_CLIENT_ID=$REACT_APP_CLIENT_ID \
    REACT_APP_CLIENT_SECRET=$REACT_APP_CLIENT_SECRET \
    REACT_APP_ONLYOFFICE_URL=$REACT_APP_ONLYOFFICE_URL \
    GENERATE_SOURCEMAP=$GENERATE_SOURCEMAP

COPY . .
RUN yarn build

FROM nginx:alpine

COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=builder /app/build /usr/share/nginx/html

EXPOSE 3000

CMD ["nginx", "-g", "daemon off;"]
