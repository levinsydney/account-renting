"""Listing URL routes."""

from django.urls import path

from apps.listings.api.views import ListingDetailView, ListingListCreateView, ListingMineView

urlpatterns = [
    path("listings/", ListingListCreateView.as_view(), name="listing-list-create"),
    path("listings/mine/", ListingMineView.as_view(), name="listing-mine"),
    path("listings/<int:pk>/", ListingDetailView.as_view(), name="listing-detail"),
]
