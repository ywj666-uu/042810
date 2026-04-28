const express = require('express');
const app = express();

function helloWorld() {
    console.log("Hello, World!");
}

app.get('/', (req, res) => {
    res.send('Hello World!');
});

module.exports = app;
