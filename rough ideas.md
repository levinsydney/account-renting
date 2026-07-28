The ducoment is about some ideas or thoughts of a games' accounts-rent platform.

1. Background 

I personally want to build a games' accounts-rent platform which contains a lot of functionalities, while i only need to mock the accounts-rent at present, and will bring ohters in as the project evolving.

2. Users of the project
Currently, what i can have in my mind about the project is there are five roles:
    1. Sellers, who publish the listings of the game accounts.
    2. Buyers, who rent the game accounts.
    3. System manager, who manages the platform, but via a different web page (admin page); and there is display panel that is via Django.
    4. Guests, who are not logged in,  can only browser the webpage.
    5. Customer service, who connects sellers, buyers and mananger to make sure transcations completed, this role will push the login process(when buyers placed a oreder, the sellers have scan the login qrcode to login games, and then customers service will confirm the login status, then push the login process to the buyer)


3. Some business logics at present
    1. One of the most business logic is deposit, when a customer wants to rent an account, he needs to pay a deposit, the deposit will be returned after the rental period ends. But details needed to be figure out, such as when the time of renting is over, the system will deduct the deposit at a certain rates.
    2. The application will integrate SMS and Wechat lgoing options, and Wechat payment and Alipay.
    3. The ralationship of services and games are many-to-many, such as i am currently only adding "三角州行动" that has features like "哈夫币". And i will import more games.

4. System Structure
    1. For frontend, build a H5 that can be browsered by PC and mobile; 
    2. For backend, Use Django and REST API
    

    