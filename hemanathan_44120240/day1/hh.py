import streamlit as st
from sklearn.datasets import load_digits
from sklearn.neural_network import MLPClassifier

st.title("Handwritten Digit Recognition Detector")


@st.cache_resource
def load_and_train():
    digits = load_digits()
    X, y = digits.data, digits.target
    model = MLPClassifier(max_iter=1000, random_state=42)
    model.fit(X[:1500], y[:1500])
    accuracy = model.score(X[1500:], y[1500:]) * 100
    return model, X, y, accuracy


model, X, y, accuracy = load_and_train()

st.metric("Accuracy", f"{accuracy:.2f}%")

idx = st.slider("Select a test sample", 1500, 1796)

st.image(
    X[idx].reshape(8, 8) / 16.0,
    width=200,
    clamp=True,
)

pred = model.predict(X[idx].reshape(1, -1))[0]
st.success(f"AI says: {pred} | Actual: {y[idx]}")