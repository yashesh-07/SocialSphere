# SocialSphere 🌐

SocialSphere is a highly scalable, distributed social media backend that efficiently handles massive news-feed generation and post-distribution loads. By utilizing a **Hybrid Fan-out Architecture** (combining Fan-out on Write and Pull on Demand), it resolves the notorious "Celebrity Problem" while delivering real-time feed experiences natively designed for immense vertical scale.

## 🏗️ High-Level Design (HLD)

The core challenge of any social network is feed generation. SocialSphere implements a **Hybrid Timeline Algorithm** across multiple microservices to guarantee near-instant load times without crushing database compute during viral spikes.

### Core Architecture Components

1. **API Gateway (FastAPI):** High-throughput Python web server handling REST endpoints for user profiles, post creation, and feed retrieval.
2. **Relational Ledger (PostgreSQL):** Stores the source-of-truth durable state (Users, Friendships, and Raw Post Data). Features strict schema integrity like alphabetically enforced bi-directional friendship links to stop symmetric data duplication.
3. **Message Broker (RabbitMQ):** Absorbs sudden spikes in post-creation requests by queuing background fan-out distribution tasks without blocking the main event loop.
4. **Asynchronous Handlers (Celery):** Distributed workers pull tasks off RabbitMQ to independently process timeline distributions across millions of nodes asynchronously.
5. **Hot-Data Matrix (Redis):** Handles ultra-fast feed hydration and timeline tracking utilizing ZSets (Sorted Sets) ordered by UNIX timestamps to keep personal feeds consistently sorted algorithmically.

### 🌊 Architectural Flowchart 

Below is the interaction flow modeling our hybrid timeline propagation logic:

```mermaid
graph TD
    Client((Client App))
    API[FastAPI Gateway]
    PG[(PostgreSQL)]
    MQ[RabbitMQ]
    Worker[Celery Fanout Worker]
    RedisCache[(Redis Cluster)]

    %% Post Creation Flow
    Client -- 1: POST /v1/posts --> API
    API -- 2: Persist raw post --> PG
    API -- 3: Hydrate Metadata --> RedisCache
    API -- 4: Enqueue Distribution --> MQ
    
    %% Async Worker Flow
    MQ -. 5: Pull Task .-> Worker
    Worker -- 6: Query Follower Count --> PG
    
    %% The Hybrid Split Decision
    Worker -- 7a: Fanout on Write (Normal User) --> RedisCache
    Worker -- 7b: Pull on Demand (Celebrity) --> RedisCache
    
    %% Feed Consumption
    Client -- A: GET /v1/me/feed --> API
    API -- B: Sync Celebrity Deltas --> RedisCache
    API -- C: Read Personal Timeline --> RedisCache
    API -- D: Hydrate Feed Objects --> RedisCache
    API -. E: Cold Storage Fallback .-> PG
```

### 🧠 The Hybrid Timeline Strategy

SocialSphere utilizes dual strategies to address different load models.

#### 1. Fan-out on Write (Push Model)
Used for **standard users** (followers < CELEBRITY_THRESHOLD).
When a user publishes a post, the background Celery worker retrieves all of their friends. It actively loops through these connections and forcibly *pushes* the new Post ID into every individual friend's chronological Redis timeline. 
* **Benefit:** Read operations (`GET /feed`) are extremely fast, practically O(1).

#### 2. Pull on Demand (Active Pull Model)
Used for **celebrities / high-profile accounts** (followers >= CELEBRITY_THRESHOLD).
Running a Fan-out loop to push a single post to 50,000,000 users crashes systems (The Justin Bieber Problem). Instead, if the threshold is met, the Celery worker places the post inside ONE globally shared `celebrity:{id}:feed` Redis stream. 
When a follower requests their feed, the API does a rapid merge combining their pre-calculated personal timeline with any new updates from the celebrities they follow.
* **Benefit:** Protects write-throughput capacities while maintaining feed continuity.

## 🚀 Getting Started

### Prerequisites

* Docker
* Docker Compose

### Fast Boot Launch

1. **Clone the repository:**
   ```bash
   git clone https://github.com/yashesh-07/SocialSphere.git
   cd SocialSphere
   ```

2. **Configure Environment:**
   Ensure you have configured your local `.env`. 

3. **Deploy the Cluster:**
   Spin up all required scalable microservices directly using our pre-built compose file.
   ```bash
   docker-compose up --build -d
   ```
   **Active Infrastructure Map:**
   * PostgreSQL (`localhost:5432`) - Relational State
   * Redis (`localhost:6379`) - Feed Timelines
   * RabbitMQ (`localhost:5672`) - Worker Queue
   * RabbitMQ Interface (`localhost:15672`) - Broker Management
   * FastAPI (`localhost:8000`) - Core Engine
   * Celery Workspace Fanout (*Detached*)

### Interacting with the Application
Once the cluster stabilizes, access the automatically generated interactive documentation directly at:
[http://localhost:8000/docs](http://localhost:8000/docs)

You can begin registering profiles `/v1/users/register`, generating content `/v1/posts`, and testing the merged timelines using `/v1/me/feed`.