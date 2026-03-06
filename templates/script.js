function tooggleInfo(id){
    let info = document.getElementById(id);
    //let btn = info.previousElementSibling;
    let currentDisplay = window.getComputedStyle(info).display;
    if(currentDisplay == "none"){
        info.style.display = "block";
    }    
    else{
        info.style.display = "none";
    }
}


