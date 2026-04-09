# Use the official Node.js 20 slim image
FROM node:20-slim

# Set the working directory
WORKDIR /app

# Copy package files
COPY package.json package-lock.json ./

# Install dependencies
RUN npm install

# Copy the rest of the application code
COPY . .

# Expose the port used by Vite
EXPOSE 5173

# Start the application in dev mode as requested in docker-compose.yml
CMD ["npm", "run", "dev", "--", "--host", "0.0.0.0"]
