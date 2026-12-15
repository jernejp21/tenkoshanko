from django.urls import path

from . import views

app_name = 'statistika'

urlpatterns = [
    path('', views.event_list, name='event_list'),
    path('dogodek/<int:event_id>/', views.event_detail, name='event_detail'),
    path(
        'dogodek/<int:event_id>/igralec/<int:player_id>/',
        views.player_detail,
        name='player_detail',
    ),
    path('dogodek/<int:event_id>/seating/', views.seating_overview, name='seating_overview'),
]
