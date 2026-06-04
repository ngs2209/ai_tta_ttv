<?php
header('Access-Control-Allow-Origin: *');
header('Access-Control-Allow-Methods: GET, POST, OPTIONS');
header('Access-Control-Allow-Headers: Content-Type, Authorization');
if ($_SERVER['REQUEST_METHOD'] === 'OPTIONS') { http_response_code(200); exit; }
$path = ltrim($_GET['p'] ?? '', '/');
$url = "http://127.0.0.1:8003/" . $path;
$body = file_get_contents('php://input');
$opts = ['http' => ['method' => $_SERVER['REQUEST_METHOD'], 'header' => 'Content-Type: application/json', 'content' => $body, 'ignore_errors' => true, 'timeout' => 120]];
$response = file_get_contents($url, false, stream_context_create($opts));
foreach ($http_response_header ?? [] as $h) { if (!preg_match('/^(Transfer-Encoding|Connection|HTTP\/)/i', $h)) header($h); }
echo $response;