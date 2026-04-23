import numpy as np
import pandas as pd
import ast
import pickle
import random
from sklearn.feature_extraction.text import CountVectorizer, TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity, linear_kernel
from sklearn.neighbors import NearestNeighbors
from nltk.stem.porter import PorterStemmer

# --- 1. Data Loading ---
movies = pd.read_csv('tmdb_5000_movies.csv')
credits = pd.read_csv('tmdb_5000_credits.csv')

movies = movies.merge(credits, on='title')
movies = movies[['movie_id', 'title', 'overview', 'genres', 'keywords', 'cast', 'crew']]
movies.dropna(inplace=True)

# --- 2. Helper Functions ---
def convert(obj):
    L = []
    for i in ast.literal_eval(obj):
        L.append(i['name'])
    return L

def convert2(obj):
    L = []
    counter = 0
    for i in ast.literal_eval(obj):
        if counter < 3:
            L.append(i['name'])
            counter += 1
        else:
            break
    return L

def fetch_director(obj):
    L = []
    for i in ast.literal_eval(obj):
        if i['job'] == 'Director':
            L.append(i['name'])
            break
    return L

# --- 3. Feature Processing ---
movies['genres'] = movies['genres'].apply(convert)
movies['keywords'] = movies['keywords'].apply(convert)
movies['cast'] = movies['cast'].apply(convert2)
movies['crew'] = movies['crew'].apply(fetch_director)
movies['overview'] = movies['overview'].apply(lambda x:x.split())

# Save genres for validation
movies['validation_genres'] = movies['genres']

def remove_spaces(L):
    return [i.replace(" ", "") for i in L]

movies['genres'] = movies['genres'].apply(remove_spaces)
movies['keywords'] = movies['keywords'].apply(remove_spaces)
movies['cast'] = movies['cast'].apply(remove_spaces)
movies['crew'] = movies['crew'].apply(remove_spaces)

movies['tags'] = movies['overview'] + movies['genres'] + movies['keywords'] + movies['cast'] + movies['crew']
movies = movies[['movie_id', 'title', 'tags', 'validation_genres']] 

movies['tags'] = movies['tags'].apply(lambda x: " ".join(x))
movies['tags'] = movies['tags'].apply(lambda x: x.lower())

# --- 4. Stemming ---
ps = PorterStemmer()
def stem(text):
    y = []
    for i in text.split():
        y.append(ps.stem(i))
    return " ".join(y)

movies['tags'] = movies['tags'].apply(stem)

# ==========================================
#      MODEL DEFINITIONS
# ==========================================
print("Building Models...")

# Model 1: Count Vectorizer + Cosine Similarity
cv = CountVectorizer(max_features=5000, stop_words='english')
vectors_cv = cv.fit_transform(movies['tags']).toarray()
similarity_cv = cosine_similarity(vectors_cv)

# Model 2: TF-IDF + Linear Kernel
tfidf = TfidfVectorizer(max_features=5000, stop_words='english')
vectors_tfidf = tfidf.fit_transform(movies['tags'])
similarity_tfidf = linear_kernel(vectors_tfidf, vectors_tfidf)

# Model 3: KNN (Euclidean)
knn = NearestNeighbors(metric='euclidean', algorithm='brute')
knn.fit(vectors_cv)

# ==========================================
#      ACCURACY CALCULATION
# ==========================================
def get_model_recs_indices(model_name, idx):
    if model_name == 'cv':
        distances = similarity_cv[idx]
        return [i[0] for i in sorted(list(enumerate(distances)), reverse=True, key=lambda x:x[1])[1:6]]
    elif model_name == 'tfidf':
        distances = similarity_tfidf[idx]
        return [i[0] for i in sorted(list(enumerate(distances)), reverse=True, key=lambda x:x[1])[1:6]]
    elif model_name == 'knn':
        distances, indices = knn.kneighbors(vectors_cv[idx].reshape(1, -1), n_neighbors=6)
        return indices[0][1:]

def calculate_accuracy(model_name):
    hits = 0
    total = 0
    random.seed(42)
    sample = random.sample(range(len(movies)), 1000)
    
    for idx in sample:
        source_genres = set(movies.iloc[idx].validation_genres)
        if not source_genres: continue
        
        recs = get_model_recs_indices(model_name, idx)
        for rec_idx in recs:
            rec_genres = set(movies.iloc[rec_idx].validation_genres)
            if not source_genres.isdisjoint(rec_genres):
                hits += 1
            total += 1
    return (hits/total) * 100 if total > 0 else 0

print("Calculating Accuracy...")
acc_cv = calculate_accuracy('cv')
acc_tfidf = calculate_accuracy('tfidf')
acc_knn = calculate_accuracy('knn')

accuracies = {
    "Model 1 (Cosine)": f"{acc_cv:.2f}%",
    "Model 2 (TF-IDF)": f"{acc_tfidf:.2f}%",
    "Model 3 (KNN)": f"{acc_knn:.2f}%"
}
print("Accuracies:", accuracies)

# ==========================================
#      SAVING FILES
# ==========================================
print("Saving pickle files...")

# 1. Main Data
pickle.dump(movies.to_dict(), open('movies_dict.pkl', 'wb'))

# 2. Model 1 Matrix
pickle.dump(similarity_cv, open('similarity_cv.pkl', 'wb'))

# 3. Model 2 Matrix
pickle.dump(similarity_tfidf, open('similarity_tfidf.pkl', 'wb'))

# 4. Model 3 (KNN) - UPDATED TO SAVE DISTANCES
knn_export = {}
for idx, title in enumerate(movies['title']):
    # Get distances AND indices
    distances, indices = knn.kneighbors(vectors_cv[idx].reshape(1, -1), n_neighbors=6)
    
    # Pack them into a list of dictionaries
    # indices[0][1:] skips the movie itself
    # distances[0][1:] skips the movie itself
    movie_recs = []
    for i, dist in zip(indices[0][1:], distances[0][1:]):
        movie_recs.append({
            "title": movies.iloc[i].title,
            "score": float(dist) # Save Euclidean Distance
        })
    
    knn_export[title] = movie_recs

pickle.dump(knn_export, open('knn_recs.pkl', 'wb'))

# 5. Accuracy Scores
pickle.dump(accuracies, open('accuracies.pkl', 'wb'))

print("Done! Run backend.py next.")