from django.urls import path

from chat import views

urlpatterns = [
    path("bots/<slug:slug>/", views.bot_info, name="bot-info"),
    path("bots/<slug:slug>/chat", views.chat, name="chat"),
]
