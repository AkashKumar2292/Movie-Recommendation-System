# 🎬 Smart Movie Matcher

**Intelligent Collaborative Filtering Recommendation Engine**

Smart Movie Matcher is a custom-built discovery platform that predicts and curates personalized film suggestions by analyzing user preferences and viewing patterns. 

The system generates Match Scores and presents a tailored watchlist to help users discover their next favorite movie effortlessly.

### ⚙️ How It Works

* User inputs their movie preferences and past ratings
* Python backend processes the data using collaborative filtering
* The engine identifies behavioral overlaps with similar users
* Suggestions are ranked dynamically by match probability
* C++ frontend interface displays the final personalized list

### 🧠 Core Engine Features

| Feature | Purpose |
| :--- | :--- |
| **User-Item Matrix** | maps users to their historically rated movies |
| **Collaborative Filtering** | finds overlapping viewer profiles and tastes |
| **Similarity Scoring** | calculates the exact match percentage for new movies |
| **C++ UI Integration** | provides a lightweight, fast interface for interaction |

### 🌟 Match Categories

| Match Level | Meaning |
| :--- | :--- |
| 🔴 **Top Match** | >90% similarity, highly recommended |
| 🟠 **Great Match** | >75% similarity, very likely to enjoy |
| 🟡 **Good Match** | >50% similarity, worth a watch |
| 🟢 **Explore** | wildcard suggestion to broaden tastes |

### 📲 Recommendation Output

The Python backend calculates the similarity scores and feeds the results directly into the C++ frontend application. 

Example output generated for the user:
> **🎬 Match Found:** 94% compatibility detected for *Inception*. Added to your Top Watchlist!

### 🛠 Tech Stack

**Frontend Interface**
* C++ 

**Backend & Data Processing**
* Python
* Collaborative Filtering Algorithms
