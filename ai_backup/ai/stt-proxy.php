<?php
header('Access-Control-Allow-Origin: *');
header('Access-Control-Allow-Methods: GET, POST, OPTIONS');
header('Access-Control-Allow-Headers: Content-Type, Authorization');
if ($_SERVER['REQUEST_METHOD'] === 'OPTIONS') { http_response_code(200); exit; }
$path = ltrim($_GET['p'] ?? '', '/');
$url = "http://127.0.0.1:8001/" . $path;
if (strpos($_SERVER['CONTENT_TYPE'] ?? '', 'multipart') !== false && isset($_FILES['file'])) {
    $ch = curl_init($url);
    curl_setopt($ch, CURLOPT_POST, true);
    curl_setopt($ch, CURLOPT_RETURNTRANSFER, true);
    curl_setopt($ch, CURLOPT_TIMEOUT, 120);
    curl_setopt($ch, CURLOPT_POSTFIELDS, ['file' => new CURLFile($_FILES['file']['tmp_name'], $_FILES['file']['type'], $_FILES['file']['name']), 'language' => $_POST['language'] ?? 'auto', 'decoder' => $_POST['decoder'] ?? 'ctc']);
    $response = curl_exec($ch);
    $code = curl_getinfo($ch, CURLINFO_HTTP_CODE);
    curl_close($ch);
    http_response_code($code);
    header('Content-Type: application/json');
    echo $response;
} else {
    $opts = ['http' => ['method' => 'GET', 'ignore_errors' => true, 'timeout' => 30]];
    $response = file_get_contents($url, false, stream_context_create($opts));
    foreach ($http_response_header ?? [] as $h) { if (!preg_match('/^(Transfer-Encoding|Connection|HTTP\/)/i', $h)) header($h); }
    echo $response;
}