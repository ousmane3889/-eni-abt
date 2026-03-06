# Ouvre le port 5000 (Flask) dans le pare-feu Windows pour que l'app mobile puisse joindre le backend.
# À exécuter en PowerShell en tant qu'administrateur : Clic droit sur PowerShell → "Exécuter en tant qu'administrateur"
$ruleName = "Flask Backend 5000 (ENI-ABT)"
$existing = Get-NetFirewallRule -DisplayName $ruleName -ErrorAction SilentlyContinue
if ($existing) {
    Write-Host "La regle '$ruleName' existe deja. Rien a faire."
    exit 0
}
New-NetFirewallRule -DisplayName $ruleName -Direction Inbound -LocalPort 5000 -Protocol TCP -Action Allow -Profile Private
Write-Host "Regle creee : port 5000 autorise (reseau prive). L'app mobile peut maintenant joindre le backend."
