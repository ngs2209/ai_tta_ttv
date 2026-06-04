<?php
$service = $_GET['service'] ?? '';
$ports = ['llm' => 8003, 'stt' => 8001, 'tts' => 8002];

if (!isset($ports[$service])) { http_response_code(400); exit; }

$port = $ports[$service];
$path = $_GET['path'] ?? '';
$url  = "http://127.0.0.1:{$port}/{$path}";

$method  = $_SERVER['REQUEST_METHOD'];
$headers = [];

foreach (getallheaders() as $k => $v) {
    if (!in_array(strtolower($k), ['host','content-length','connection'])) {
        $headers[] = "$k: $v";
    }
}

$ctx = stream_context_create(['http' => [
    'method'        => $method,
    'header'        => implode("\r\n", $headers),
    'content'       => file_get_contents('php://input'),
    'ignore_errors' => true,
    'timeout'       => 120,
]]);

$response = file_get_contents($url, false, $ctx);
$code     = 200;

foreach ($http_response_header ?? [] as $h) {
    if (preg_match('/^HTTP\/\d+\.?\d*\s+(\d+)/', $h, $m)) {
        $code = (int)$m[1];
    } elseif (!preg_match('/^(Transfer-Encoding|Connection):/i', $h)) {
        header($h);
    }
}

header('Access-Control-Allow-Origin: *');
header('Access-Control-Allow-Methods: GET, POST, OPTIONS');
header('Access-Control-Allow-Headers: Content-Type, Authorization');

if ($method === 'OPTIONS') { http_response_code(200); exit; }

http_response_code($code);
echo $response;
