# QuickBite Live — MVP Design

## 1. Project Overview

QuickBite Live is a real-time food delivery simulator API.

```text
Order Created
      ↓
Restaurant Automatically Accepts
      ↓
Nearest Available Rider Found
      ↓
Rider Assigned
      ↓
Order Picked Up
      ↓
Order Delivered
```

For the current MVP, every valid order is automatically accepted by the restaurant.

Manual restaurant acceptance and rejection are future features.

---

## 2. MVP Features

1. Create an order.
2. Get an order by ID.
3. Automatically accept the order.
4. Find and assign the nearest available rider within 5 km.
5. Mark the order as picked up.
6. Mark the order as delivered.
7. Publish order lifecycle events through RabbitMQ.
8. Process rider assignment and notifications through workers.

---

## 3. Order Status Flow

```text
CREATED
    ↓
ASSIGNED
    ↓
PICKED_UP
    ↓
DELIVERED
```

### Initial Order State

```text
status   = CREATED
rider_id = NULL
```

### After Rider Assignment

```text
order.status   = ASSIGNED
order.rider_id = assigned rider ID
rider.status   = BUSY
```

### After Delivery

```text
order.status = DELIVERED
rider.status = AVAILABLE
```

`ACCEPTED` and `MOVING` are not persisted order statuses in the MVP.

---

## 4. Database Schema

### Restaurant

```text
- id                    PK
- name                  NOT NULL
- restaurant_latitude   NOT NULL
- restaurant_longitude  NOT NULL
```

### Customer

```text
- id    PK
- name  NOT NULL
```

### Rider

```text
- id               PK
- name             NOT NULL
- rider_latitude   NOT NULL
- rider_longitude  NOT NULL
- status           RiderStatus
```

### Order

```text
- id                  PK
- customer_id         FK → Customer(id)
- restaurant_id       FK → Restaurant(id)
- rider_id            NULLABLE FK → Rider(id)
- delivery_latitude   NOT NULL
- delivery_longitude  NOT NULL
- status              OrderStatus
- created_at          datetime
- updated_at          datetime
```

---

## 5. Current Application Structure

```text
quickbite-live/
├── app/
│   ├── api/
│   │   └── orders.py
│   ├── messaging/
│   │   ├── connection.py
│   │   ├── events.py
│   │   └── publisher.py
│   ├── services/
│   │   └── orders.py
│   ├── workers/
│   │   ├── assignment_worker.py
│   │   └── notification_worker.py
│   ├── database.py
│   ├── main.py
│   ├── models.py
│   └── schemas.py
├── docker-compose.yml
├── docs/
│   └── mvp-design.md
└── requirements.txt
```

---

## 6. API Design

### 6.1 Create Order

```text
POST /orders
```

#### Create Order Flow

```text
Receive OrderCreate
        ↓
Validate customer_id
        ↓
Validate restaurant_id
        ↓
Validate delivery latitude and longitude
        ↓
Automatically accept the order
        ↓
Create order:
    status = CREATED
    rider_id = NULL
        ↓
Save and commit the order
        ↓
Create OrderCreatedEvent
        ↓
Publish with routing_key = "order.created"
        ↓
Return OrderCreateResponse
```

The API does not wait for rider assignment.

`order.created` publishing requires a matching queue route. If the assignment
queue is not declared and bound, publishing fails instead of silently dropping
the event. Start the RiderAssignmentWorker before creating orders.

#### OrderCreate Schema

```python
class OrderCreate(BaseModel):
    customer_id: int
    restaurant_id: int
    delivery_latitude: float
    delivery_longitude: float
```

---

### 6.2 Get Order by ID

```text
GET /orders/{order_id}
        ↓
Return OrderDetailResponse
```

#### OrderDetailResponse Schema

```python
class OrderDetailResponse(BaseModel):
    id: int
    restaurant_id: int
    customer_id: int
    status: OrderStatus
    rider_id: int | None
    delivery_latitude: float
    delivery_longitude: float
    created_at: datetime
    updated_at: datetime
```

---

### 6.3 Pick Up Order

```text
POST /orders/{order_id}/pickup
```

```text
Rider selects the order using order_id
        ↓
Update order status to PICKED_UP
        ↓
Commit the database transaction
        ↓
Create OrderPickedUpEvent
        ↓
Publish with routing_key = "order.picked_up"
        ↓
Return OrderDetailResponse
```

---

### 6.4 Deliver Order

```text
POST /orders/{order_id}/deliver
```

```text
Rider selects the order using order_id
        ↓
Update order status to DELIVERED
        ↓
Update rider status to AVAILABLE
        ↓
Commit both changes in one transaction
        ↓
Create OrderDeliveredEvent
        ↓
Publish with routing_key = "order.delivered"
        ↓
Return OrderDetailResponse
```

---

## 7. Nearest Rider Assignment

The worker calls:

```text
assign_nearest_available_rider(order_id)
```

The service performs:

```text
Get the order
        ↓
Get restaurant location using restaurant_id
        ↓
Find nearest AVAILABLE rider within 5 km
using the Haversine Formula
        ↓
Update order:
    rider_id = selected rider ID
    status = ASSIGNED
        ↓
Update rider:
    status = BUSY
        ↓
Commit all changes in one transaction
        ↓
Return updated Order object
```

The service performs database work only. It does not publish events or ACK messages.

---

## 8. Messaging Structure

```text
app/
└── messaging/
    ├── connection.py
    ├── publisher.py
    └── events.py
```

### connection.py

```text
Create and return a robust RabbitMQ connection.
```

### publisher.py

```text
Contain RabbitMQPublisher and publish().
```

### events.py

```text
OrderCreatedEvent
OrderAssignedEvent
OrderPickedUpEvent
OrderDeliveredEvent
```

---

## 9. RabbitMQ Configuration

```text
Exchange Name      = quickbite.events
Exchange Type      = Direct Exchange
Exchange Durable   = Yes
Queue Durable      = Yes
Messages           = Persistent
Publisher Confirms = ON
Prefetch Count     = 1
Acknowledgement    = Manual
```

The event type is also used as the routing key:

```text
order.created
order.assigned
order.picked_up
order.delivered
```

---

## 10. RabbitMQ Publisher

```text
app/messaging/publisher.py
```

```text
class RabbitMQPublisher:

    ├── __init__(connection, exchange_name)
    ├── initialize()
    └── publish(event)
```

### initialize()

```text
Create channel
        ↓
Declare durable Direct Exchange
        ↓
Store exchange for publishing
```

---

## 11. Publishing an Event

```text
Convert Pydantic event into bytes
        ↓
Create persistent RabbitMQ message
        ↓
Publish using event.event_type as routing key
        ↓
Wait for publisher confirmation
```

### Message Properties

```text
body
content_type   = application/json
delivery_mode = Persistent
message_id     = str(event.event_id)
type           = event.event_type
```

---

## 12. Event Models

All events use a UUID `event_id` and UTC `occurred_at`.

### 12.1 OrderCreatedEvent

```python
class OrderCreatedEvent(BaseModel):
    event_id: UUID
    event_type: Literal["order.created"]
    occurred_at: datetime
    order_id: int
```

---

### 12.2 OrderAssignedEvent

```python
class OrderAssignedEvent(BaseModel):
    event_id: UUID
    event_type: Literal["order.assigned"]
    occurred_at: datetime

    order_id: int
    rider_id: int

    restaurant_latitude: float
    restaurant_longitude: float
    delivery_latitude: float
    delivery_longitude: float
```

`restaurant_id` and `customer_id` are not required in this event.

`order_id` lets the rider select the correct order. Both locations are sent directly for the rider notification.

---

### 12.3 OrderPickedUpEvent

```python
class OrderPickedUpEvent(BaseModel):
    event_id: UUID
    event_type: Literal["order.picked_up"]
    occurred_at: datetime
    order_id: int
```

---

### 12.4 OrderDeliveredEvent

```python
class OrderDeliveredEvent(BaseModel):
    event_id: UUID
    event_type: Literal["order.delivered"]
    occurred_at: datetime
    order_id: int
```

---

## 13. Worker Structure

```text
app/
└── workers/
    ├── assignment_worker.py
    │   └── RiderAssignmentWorker
    └── notification_worker.py
        └── NotificationWorker
```

Each worker has its own consumer setup, queue, bindings, and `handle_message()` implementation.

```text
__init__()
initialize()
start()
handle_message()
stop()
```

A shared `BaseWorker` is not required for the MVP.

---

## 14. RiderAssignmentWorker

```text
queue_name     = rider.assignment.worker
exchange_name  = quickbite.events
prefetch_count = 1
binding_key    = order.created
```

### initialize()

```text
Create channel
        ↓
Set prefetch_count = 1
        ↓
Declare durable exchange and queue
        ↓
Bind queue using "order.created"
```

---

## 15. Rider Assignment Message Flow

```text
RiderAssignmentWorker receives "order.created"
        ↓
Validate OrderCreatedEvent
        ↓
Call assign_nearest_available_rider(order_id)
        ↓
Database transaction successfully commits
        ↓
Receive updated Order object
        ↓
Create OrderAssignedEvent
        ↓
Publish with routing_key = "order.assigned"
        ↓
ACK the original "order.created" message
```

The original message is ACKed only after the database commit and successful event publish.

```text
Invalid event     → reject(requeue=False)
Temporary failure → nack(requeue=True)
Success           → ACK
```

If no rider is available within 5 km, the order remains `CREATED` and the
worker ACKs the message. The current MVP test data assumes this path does not
occur during normal testing.

RabbitMQ delivery is at-least-once. If an `order.created` message is
redelivered after an ACK/publish uncertainty and the order is already
`ASSIGNED`, the worker publishes `order.assigned` again before ACKing.
Future notification handling must tolerate duplicate events.

---

## 16. NotificationWorker

```text
queue_name     = notification.worker
exchange_name  = quickbite.events
prefetch_count = 1
binding_keys:
    - order.assigned
    - order.picked_up
    - order.delivered
```

The worker routes each event to a separate handler:

```python
if event.event_type == "order.assigned":
    handle_order_assigned(event)

elif event.event_type == "order.picked_up":
    handle_order_picked_up(event)

elif event.event_type == "order.delivered":
    handle_order_delivered(event)
```

The NotificationWorker has one responsibility: send order-related notifications.

---

## 17. Notifications

### Order Assigned

```text
Use rider_id to get rider name
        ↓
Use order_id to identify order and customer
        ↓
Notify customer about assigned rider
        ↓
Notify rider about new delivery
```

Rider notification contains:

```text
- Order ID
- Restaurant location
- Delivery location
```

### Order Picked Up

```text
Use order_id to identify the customer
        ↓
Notify customer that the order was picked up
```

### Order Delivered

```text
Use order_id to identify the customer
        ↓
Notify customer that the order was delivered
```

The rider is notified only for `order.assigned`.

The NotificationWorker and its queue are not implemented in the current
messaging milestone. Until that worker exists, `order.assigned` is intentionally
published without a bound notification queue and is discarded by RabbitMQ.

---

## 18. Complete Event Flow

### 18.1 Order Creation and Assignment

```text
POST /orders
        ↓
Commit order with CREATED and rider_id = NULL
        ↓
Create OrderCreatedEvent
        ↓
Publish "order.created"
        ↓
Return OrderCreateResponse
        ↓
RiderAssignmentWorker assigns rider
        ↓
Commit order and rider changes
        ↓
Create OrderAssignedEvent
        ↓
Publish "order.assigned"
        ↓
ACK "order.created"
        ↓
NotificationWorker notifies customer and rider
```

### 18.2 Order Pickup

```text
POST /orders/{order_id}/pickup
        ↓
Commit status = PICKED_UP
        ↓
Create OrderPickedUpEvent
        ↓
Publish "order.picked_up"
        ↓
NotificationWorker notifies customer
```

### 18.3 Order Delivery

```text
POST /orders/{order_id}/deliver
        ↓
Commit order = DELIVERED and rider = AVAILABLE
        ↓
Create OrderDeliveredEvent
        ↓
Publish "order.delivered"
        ↓
NotificationWorker notifies customer
```

---

## 19. Complete MVP Flow

```text
Customer creates order
        ↓
Save order as CREATED with rider_id = NULL
        ↓
Create OrderCreatedEvent
        ↓
Publish "order.created"
        ↓
RiderAssignmentWorker finds nearest available rider
        ↓
Commit order = ASSIGNED and rider = BUSY
        ↓
Create OrderAssignedEvent
        ↓
Publish "order.assigned"
        ↓
NotificationWorker notifies customer and rider
        ↓
Rider selects order and clicks Pickup
        ↓
Commit order = PICKED_UP
        ↓
Create OrderPickedUpEvent
        ↓
Publish "order.picked_up"
        ↓
NotificationWorker notifies customer
        ↓
Rider selects order and clicks Deliver
        ↓
Commit order = DELIVERED and rider = AVAILABLE
        ↓
Create OrderDeliveredEvent
        ↓
Publish "order.delivered"
        ↓
NotificationWorker notifies customer
```

---

## 20. Future Scope

```text
- Restaurant manual accept/reject.
- ACCEPTED and REJECTED statuses.
- Payments.
- Invoice and order history.
- Analytics worker and admin dashboard.
- Production-grade live GPS tracking.
- Transactional Outbox Pattern.
```

---

## 21. Final Design Decisions

```text
- Order creation sets CREATED and rider_id = NULL.
- Rider assignment happens asynchronously.
- Services perform database work only.
- Workers call services, create events, publish, and ACK/NACK.
- Each worker owns its consumer setup and queue.
- OrderAssignedEvent contains order_id, rider_id, and both locations.
- NotificationWorker uses separate handlers for different event types.
- Delivery makes the rider AVAILABLE again.
- Every lifecycle event is created before it is published.
```
