# from django.shortcuts import render, get_object_or_404, redirect
# from django.contrib.auth.decorators import login_required
# from rest_framework.decorators import api_view, permission_classes
# from rest_framework.permissions import IsAuthenticated
# from rest_framework.response import Response
# from rest_framework import status
# from .models import Order, OrderItem
# from users.models import Address
#
#
# @login_required
# def order_success(request, order_number):
#     order = get_object_or_404(Order, order_number=order_number, user=request.user)
#     return render(request, "orders/success.html", {"order": order})
#
#
# @api_view(["POST"])
# @permission_classes([IsAuthenticated])
# def cancel_order(request, order_id):
#     try:
#         order = get_object_or_404(Order, id=order_id, user=request.user)
#
#         # Check if order can be cancelled
#         if order.status != Order.StatusChoices.PENDING:
#             return Response(
#                 {"error": "Only pending orders can be cancelled"},
#                 status=status.HTTP_400_BAD_REQUEST,
#             )
#
#         # Update order status
#         order.status = Order.StatusChoices.CANCELLED
#         order.save()
#
#         return Response({"message": "Order cancelled successfully"})
#
#     except Exception as e:
#         return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)
from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status
from .models import Order, OrderItem
from users.models import Address
from django.db.models import Sum, Count
from django.utils.timezone import now
import calendar

@login_required
def order_success(request, order_number):
    order = get_object_or_404(Order, order_number=order_number, user=request.user)
    return render(request, "orders/success.html", {"order": order})


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def cancel_order(request, order_id):
    try:
        order = get_object_or_404(Order, id=order_id, user=request.user)

        # Check if order can be cancelled
        if order.status != Order.StatusChoices.PENDING:
            return Response(
                {"error": "Only pending orders can be cancelled"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Update order status
        order.status = Order.StatusChoices.CANCELLED
        order.save()

        return Response({"message": "Order cancelled successfully"})

    except Exception as e:
        return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def monthly_summary_data(request):
    current_year = now().year
    income_data = []
    order_data = []

    for month in range(1, 13):
        month_orders = Order.objects.filter(user=request.user, created__year=current_year, created__month=month)
        total_income = month_orders.aggregate(total=Sum('total_amount'))['total'] or 0
        order_count = month_orders.aggregate(count=Count('id'))['count'] or 0

        month_name = calendar.month_name[month]
        income_data.append({
            "y": total_income,
            "monthID": str(month),
            "monthName": month_name,
            "dayWiseData": "{}",
            "type": "income"
        })
        order_data.append({
            "y": order_count,
            "monthID": str(month),
            "monthName": month_name,
            "dayWiseData": "{}",
            "type": "order"
        })

    return Response({
        "income": income_data,
        "order": order_data
    })

