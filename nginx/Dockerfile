FROM nginx:alpine

# Remove default configuration
RUN rm /etc/nginx/nginx.conf

# Copy our custom configuration
COPY nginx.conf /etc/nginx/nginx.conf

# Nginx will listen on 8001
EXPOSE 8001
