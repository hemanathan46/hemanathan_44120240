# Project Summary – Movie Recommendation Assistant

## Overview
Movie Recommendation Assistant is a small Python application that helps users discover movies from a CSV catalogue. Users can explore titles using preferences such as genre and language, and the application ranks suitable options using the available movie metadata.

## Problem
Choosing a movie can take time when a catalogue contains many titles and the user has a particular mood, genre, or language preference.

## Approach
- Store movie details in a CSV file.
- Load and validate the catalogue with Python and Pandas.
- Filter titles using user preferences.
- Rank suitable titles and show short explanations.
- Present results through a Streamlit interface.

## Expected outcome
A simple and understandable movie-discovery experience using a small catalogue. Recommendation quality depends on the completeness and accuracy of the dataset.

## Limitations
The sample catalogue is limited, and recommendations are based on the available metadata rather than a large-scale trained model.
