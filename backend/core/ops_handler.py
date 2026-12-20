"""Entry point of the Operations Lambda: routes API Gateway paths to Maps-Ops' handlers."""
from common.router import router
from operations import analytics_handler, deliveries_handler, map_handler

handler = router({
    "POST /api/v1/deliveries": deliveries_handler.create_delivery,
    "GET /api/v1/deliveries": deliveries_handler.list_deliveries,
    "GET /api/v1/deliveries/{id}": deliveries_handler.get_delivery,
    "PATCH /api/v1/deliveries/{id}/status": deliveries_handler.update_delivery_status,
    "GET /api/v1/analytics/summary": analytics_handler.get_summary,
    "GET /api/v1/analytics/resources": analytics_handler.get_resources,
    "GET /api/v1/map/markers": map_handler.get_markers,
})
