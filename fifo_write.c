#include <stdio.h>
#include <fcntl.h>
#include <unistd.h>

int main() {
    int fd = open("myfifo", O_WRONLY);
    char msg[] = "Data from FIFO writer";

    write(fd, msg, sizeof(msg));
    close(fd);
    return 0;
}
