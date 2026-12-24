from rest_framework.pagination import PageNumberPagination


class UserPaginator(PageNumberPagination):
    page_size = 10

class SyllabusPagination(PageNumberPagination):
    page_size = 10
    page_size_query_param = 'page_size'
    max_page_size = 1000

class TemplatePagination(PageNumberPagination):
    page_size = 10

class FacultyPagination(PageNumberPagination):
    page_size = 10

class LecturerPagination(PageNumberPagination):
    page_size = 10

class SubjectsPagination(PageNumberPagination):
    page_size = 10

class LearningMaterialsPagination(PageNumberPagination):
    page_size = 10

class MajorPagination(PageNumberPagination):
    page_size = 10

class TrainingPagination(PageNumberPagination):
    page_size = 10

class ProgrammeLearningOutcomePagination(PageNumberPagination):
    page_size = 10


class NotificationPagination(PageNumberPagination):
    page_size = 10
    page_size_query_param = 'page_size'
    max_page_size = 50